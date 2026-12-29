"""Campagnes : cadrage, validations consignées, cycle de vie, activités de terrain, contenus.

La direction (ou le propriétaire) cadre et valide. Le responsable des bénévoles lit le cadrage et
tient les activités. Passer à « Prêt » ou « En cours » exige les prérequis réunis.
"""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, diffusion, horloge, liens, vues
from campagnes.acces import Contexte
from campagnes.comptages import decomposer
from campagnes.models import Activite, Affectation, Campagne, Contenu, Structure
from campagnes.referentiel import (
    LANCEES,
    PILOTAGE,
    Autorisation,
    Cycle,
    Role,
    StatutActivite,
    StatutContenu,
)
from campagnes.routes import (
    COORDINATEUR,
    PILOTE,
    PROPRIETAIRE_SEUL,
    conflit,
    introuvable,
    invalide,
    parametres,
)
from campagnes.schemas import (
    ActiviteEntree,
    CampagneEntree,
    ContenuEntree,
    CycleEntree,
    RecrutementEntree,
    RegleDePublication,
    StructureEntree,
    ValidationContenu,
    ValidationsEntree,
)
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["campagnes"])

# D'un état vers les suivants admis. On n'efface pas une campagne : on la clôture, on l'archive.
# Une campagne en cours se met en pause et se réactive ; une campagne clôturée se rouvre tant
# que ses données nominatives n'ont pas été effacées.
TRANSITIONS: dict[str, tuple[Cycle, ...]] = {
    Cycle.BROUILLON: (Cycle.PRET,),
    Cycle.PRET: (Cycle.BROUILLON, Cycle.EN_COURS),
    Cycle.EN_COURS: (Cycle.EN_PAUSE, Cycle.CLOTUREE),
    Cycle.EN_PAUSE: (Cycle.EN_COURS, Cycle.CLOTUREE),
    Cycle.CLOTUREE: (Cycle.EN_COURS, Cycle.ARCHIVEE),
    Cycle.ARCHIVEE: (),
}
CADRAGE = (
    "nom", "theme", "mode", "structure_id", "region", "commune", "lieux", "public",
    "taille_audience", "langues", "debut_le", "fin_le", "objectif", "changement", "canaux",
    "constat", "sources_constat", "relecture_clinique_requise", "portail_partenaire",
    "objectif_partenaire", "recrutement_ouvert", "conservation_jusqu_au",
)  # fmt: skip

# Ce qu'une copie reprend. Ni dates, ni accords, ni chiffres, ni nom de personne, ni fichier : une
# copie est un brouillon à dater et à faire valider comme une campagne neuve.
A_COPIER = (
    "theme", "mode", "structure_id", "region", "commune", "lieux", "public", "taille_audience",
    "langues", "objectif", "changement", "canaux", "constat", "sources_constat",
    "relecture_clinique_requise", "objectif_partenaire", "slogan", "couleur",
    "attestation_jours_requis", "attestation_ouverture", "remuneree",
)  # fmt: skip
ACTIVITE_A_COPIER = (
    "titre",
    "nature",
    "lieu",
    "description",
    "prevu",
    "places",
    "materiel",
    "secours",
)
CONTENU_A_COPIER = (
    "titre", "format", "canal", "texte_publication", "mots_cles", "legendes", "comptes",
    "liens_comptes",
)  # fmt: skip


# --- Structures -------------------------------------------------------------------------------


@routeur.get("/structures", summary="Structures qui demandent ou soutiennent des campagnes")
async def lister_les_structures(
    _: Contexte = Depends(PILOTE), session: AsyncSession = Depends(session_db)
) -> list[dict[str, Any]]:
    structures = await session.scalars(select(Structure).order_by(Structure.nom).limit(500))
    return [vues.structure(s) for s in structures]


@routeur.post("/structures", status_code=status.HTTP_201_CREATED, summary="Ajouter une structure")
async def creer_une_structure(
    donnees: StructureEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    structure = Structure(**donnees.model_dump(exclude={"revision_attendue"}))
    session.add(structure)
    await session.flush()
    acces.tracer(session, ctx, request, "structure.creee", "structure", structure.id)
    await session.commit()
    return vues.structure(structure)


@routeur.patch("/structures/{structure_id}", summary="Corriger une structure")
async def modifier_une_structure(
    structure_id: UUID,
    donnees: StructureEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    structure = await session.get(Structure, structure_id, with_for_update=True)
    if structure is None:
        raise introuvable("Structure inconnue")
    acces.verifier_revision(structure, donnees.revision_attendue)
    for champ, valeur in donnees.model_dump(exclude={"revision_attendue"}).items():
        setattr(structure, champ, valeur)
    structure.revision += 1
    acces.tracer(session, ctx, request, "structure.modifiee", "structure", structure.id)
    await session.commit()
    return vues.structure(structure)


@routeur.put(
    "/structures/{structure_id}/regle-de-publication",
    summary="La direction de cette organisation publie seule, ou après mon accord",
)
async def regler_la_publication(
    structure_id: UUID,
    donnees: RegleDePublication,
    request: Request,
    ctx: Contexte = Depends(PROPRIETAIRE_SEUL),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    structure = await session.get(Structure, structure_id, with_for_update=True)
    if structure is None:
        raise introuvable("Structure inconnue")
    structure.validation_proprietaire = donnees.validation_proprietaire
    structure.revision += 1
    acces.tracer(
        session, ctx, request, "structure.reglee", "structure", structure.id,
        {"validation_proprietaire": structure.validation_proprietaire},
    )  # fmt: skip
    await session.commit()
    return vues.structure(structure)


# --- Campagnes --------------------------------------------------------------------------------


async def _activites(session: AsyncSession, campagne: Campagne) -> list[Activite]:
    resultat = await session.scalars(
        select(Activite)
        .where(Activite.campagne_id == campagne.id)
        .order_by(Activite.jour.nulls_last(), Activite.heure_debut.nulls_last(), Activite.id)
    )
    return list(resultat)


async def _detail(
    session: AsyncSession, ctx: Contexte, request: Request, campagne: Campagne
) -> dict[str, Any]:
    structure = (
        await session.get(Structure, campagne.structure_id) if campagne.structure_id else None
    )
    return vues.campagne_detail(
        campagne,
        await _activites(session, campagne),
        structure,
        parametres(request),
        complet=ctx.a(*PILOTAGE),
    )


async def _cadrer(session: AsyncSession, campagne: Campagne, donnees: CampagneEntree) -> None:
    if donnees.debut_le and donnees.fin_le and donnees.fin_le < donnees.debut_le:
        raise invalide("La fin de la campagne précède son début.")
    if donnees.structure_id and await session.get(Structure, donnees.structure_id) is None:
        raise invalide("Structure inconnue.")
    fin_conservation = donnees.conservation_jusqu_au
    if fin_conservation and donnees.fin_le and fin_conservation < donnees.fin_le:
        raise invalide("La conservation ne peut pas finir avant la campagne.")
    for champ in CADRAGE:
        setattr(campagne, champ, getattr(donnees, champ))


@routeur.get("/campagnes", summary="Les campagnes de mon périmètre")
async def lister_les_campagnes(
    ctx: Contexte = Depends(COORDINATEUR), session: AsyncSession = Depends(session_db)
) -> list[dict[str, Any]]:
    requete = select(Campagne).order_by(Campagne.numero.desc()).limit(500)
    if not ctx.toutes_campagnes:
        requete = requete.where(Campagne.id.in_(ctx.campagnes))
    return [vues.campagne_resume(c) for c in await session.scalars(requete)]


@routeur.post("/campagnes", status_code=status.HTTP_201_CREATED, summary="Ouvrir une campagne")
async def creer_une_campagne(
    donnees: CampagneEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    if not ctx.toutes_campagnes:
        raise acces.refuser("Ouvrir une campagne demande un accès à toutes les campagnes.")
    campagne = Campagne(cree_par=ctx.compte_id)
    await _cadrer(session, campagne, donnees)
    session.add(campagne)
    await session.flush()
    acces.tracer(session, ctx, request, "campagne.creee", "campagne", campagne.reference)
    await session.commit()
    return await _detail(session, ctx, request, campagne)


@routeur.post(
    "/campagnes/{reference}/copie",
    status_code=status.HTTP_201_CREATED,
    summary="Repartir d'une campagne déjà faite",
)
async def copier_une_campagne(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    if not ctx.toutes_campagnes:
        raise acces.refuser("Ouvrir une campagne demande un accès à toutes les campagnes.")
    source = await acces.campagne(session, ctx, reference)
    copie = Campagne(
        nom=f"Copie de {source.nom}"[:200],
        cree_par=ctx.compte_id,
        **{champ: getattr(source, champ) for champ in A_COPIER},
    )
    session.add(copie)
    await session.flush()
    for a in await _activites(session, source):
        if a.statut == StatutActivite.ANNULEE:
            continue
        a_demander = a.autorisation != Autorisation.SANS_OBJET
        session.add(
            Activite(
                campagne_id=copie.id,
                autorisation=Autorisation.A_DEMANDER if a_demander else Autorisation.SANS_OBJET,
                **{champ: getattr(a, champ) for champ in ACTIVITE_A_COPIER},
            )
        )
    # Les textes de la chaîne de YASAL, à valider de nouveau ; ceux d'un partenaire sont à lui.
    textes = await session.scalars(
        select(Contenu)
        .where(
            Contenu.campagne_id == source.id,
            Contenu.structure_id.is_(None),
            Contenu.retire_le.is_(None),
        )
        .order_by(Contenu.id)
    )
    for c in textes:
        session.add(
            Contenu(
                campagne_id=copie.id,
                depose_par=ctx.compte_id,
                **{champ: getattr(c, champ) for champ in CONTENU_A_COPIER},
            )
        )
    acces.tracer(
        session, ctx, request, "campagne.copiee", "campagne", copie.reference,
        {"source": source.reference},
    )  # fmt: skip
    await session.commit()
    return await _detail(session, ctx, request, copie)


@routeur.get("/campagnes/{reference}", summary="Une campagne")
async def lire_une_campagne(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    return await _detail(session, ctx, request, await acces.campagne(session, ctx, reference))


@routeur.patch("/campagnes/{reference}", summary="Corriger le cadrage")
async def modifier_une_campagne(
    reference: str,
    donnees: CampagneEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.verifier_revision(campagne, donnees.revision_attendue)
    acces.ouverte(campagne)
    await _cadrer(session, campagne, donnees)
    if campagne.fin_le is None and await session.scalar(
        select(Affectation.id).where(Affectation.campagne_id == campagne.id).limit(1)
    ):
        raise conflit(
            "Des missions existent : la campagne garde une date de fin, qui fixe leur effacement."
        )
    if campagne.cycle in LANCEES:
        manquants = vues.prerequis(campagne, await _activites(session, campagne))["manquants"]
        if manquants:
            raise conflit(
                "Cette correction retirerait un prérequis de lancement : " + " ; ".join(manquants)
            )
    campagne.revision += 1
    acces.tracer(session, ctx, request, "campagne.modifiee", "campagne", campagne.reference)
    await session.commit()
    return await _detail(session, ctx, request, campagne)


@routeur.put("/campagnes/{reference}/recrutement", summary="Ouvrir ou fermer le recrutement")
async def regler_le_recrutement(
    reference: str,
    donnees: RecrutementEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """À part du cadrage : qui tient l'espace Bénévoles recrute sans pouvoir changer le reste."""
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.verifier_revision(campagne, donnees.revision_attendue)
    acces.ouverte(campagne)
    campagne.recrutement_ouvert = donnees.ouvert
    campagne.revision += 1
    acces.tracer(
        session, ctx, request, "campagne.recrutement", "campagne", campagne.reference,
        {"ouvert": donnees.ouvert},
    )  # fmt: skip
    await session.commit()
    return await _detail(session, ctx, request, campagne)


@routeur.put("/campagnes/{reference}/validations", summary="Consigner les accords obtenus")
async def consigner_les_validations(
    reference: str,
    donnees: ValidationsEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.verifier_revision(campagne, donnees.revision_attendue)
    acces.ouverte(campagne)
    if donnees.validation_medicale and not donnees.relecteur_clinique:
        raise invalide("Nommez le relecteur avant de consigner son accord.")
    for champ in (
        "validation_medicale",
        "validation_direction",
        "validation_structure",
        "relecteur_clinique",
        "reference_validations",
    ):
        setattr(campagne, champ, getattr(donnees, champ))
    if campagne.cycle in LANCEES:
        manquants = vues.prerequis(campagne, await _activites(session, campagne))["manquants"]
        if manquants:
            raise conflit("Une campagne lancée garde ses accords : " + " ; ".join(manquants))
    campagne.revision += 1
    acces.tracer(
        session,
        ctx,
        request,
        "campagne.validations",
        "campagne",
        campagne.reference,
        {
            "medicale": campagne.validation_medicale,
            "direction": campagne.validation_direction,
            "structure": campagne.validation_structure,
        },
    )
    await session.commit()
    return await _detail(session, ctx, request, campagne)


@routeur.post("/campagnes/{reference}/cycle", summary="Faire avancer la campagne")
async def changer_le_cycle(
    reference: str,
    donnees: CycleEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.verifier_revision(campagne, donnees.revision_attendue)
    if donnees.cycle not in TRANSITIONS[campagne.cycle]:
        raise conflit("Ce changement d'état n'est pas prévu depuis l'état actuel.")
    if campagne.cycle == Cycle.CLOTUREE and campagne.nominatif_efface_le is not None:
        raise conflit(
            "Les données des bénévoles de cette campagne sont effacées : elle ne se rouvre plus."
        )
    if donnees.cycle in (Cycle.PRET, Cycle.EN_COURS):
        manquants = vues.prerequis(campagne, await _activites(session, campagne))["manquants"]
        if manquants:
            raise conflit("Prérequis manquants : " + " ; ".join(manquants))
    avant, campagne.cycle = campagne.cycle, donnees.cycle
    # La clôture date l'effacement des vidéos (un jour après) ; rouverte, la campagne les garde.
    if campagne.cycle == Cycle.CLOTUREE:
        campagne.cloturee_le = horloge.maintenant()
    elif campagne.cycle != Cycle.ARCHIVEE:
        campagne.cloturee_le = None
    campagne.revision += 1
    acces.tracer(
        session,
        ctx,
        request,
        "campagne.cycle",
        "campagne",
        campagne.reference,
        {"avant": avant, "apres": campagne.cycle},
    )
    await session.commit()
    return await _detail(session, ctx, request, campagne)


# --- Activités de terrain ---------------------------------------------------------------------


def _controler_activite(donnees: ActiviteEntree) -> None:
    if (donnees.heure_debut is None) != (donnees.heure_fin is None):
        raise invalide("Renseignez l'heure de début et l'heure de fin, ou aucune.")
    if donnees.heure_debut and donnees.heure_fin and donnees.heure_fin <= donnees.heure_debut:
        raise invalide("L'heure de fin suit l'heure de début, dans la même journée.")
    confirmee = donnees.statut in (StatutActivite.CONFIRMEE, StatutActivite.REALISEE)
    if confirmee and not (donnees.jour and donnees.lieu):
        raise invalide("Une activité confirmée a une date et un lieu.")
    if donnees.observe is not None and not donnees.preuve:
        raise invalide("Un comptage observé cite sa preuve agrégée (feuille de comptage, rapport).")
    if donnees.statut == StatutActivite.REALISEE and donnees.observe is None:
        raise invalide("Une activité réalisée a un comptage observé, même « moins de 5 ».")


def _remplir_activite(activite: Activite, donnees: ActiviteEntree, ctx: Contexte) -> None:
    for champ in (
        "titre", "nature", "jour", "heure_debut", "heure_fin", "lieu", "responsable", "prevu",
        "places", "description", "preuve", "statut", "autorisation", "materiel", "secours",
    ):  # fmt: skip
        setattr(activite, champ, getattr(donnees, champ))
    activite.observe, activite.observe_petit = decomposer(donnees.observe)
    # Ce que voient les partenaires se décide au pilotage : le responsable des bénévoles tient
    # les activités sans changer ce partage.
    if ctx.a(*PILOTAGE):
        activite.partage_partenaire = donnees.partage_partenaire


@routeur.get("/campagnes/{reference}/activites", summary="Activités de terrain de la campagne")
async def lister_les_activites(
    reference: str,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> list[dict[str, Any]]:
    campagne = await acces.campagne(session, ctx, reference)
    return [vues.activite(a) for a in await _activites(session, campagne)]


@routeur.post(
    "/campagnes/{reference}/activites",
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter une activité de terrain",
)
async def creer_une_activite(
    reference: str,
    donnees: ActiviteEntree,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference, verrou=True)
    acces.ouverte(campagne)
    _controler_activite(donnees)
    nombre = await session.scalar(
        select(func.count()).select_from(Activite).where(Activite.campagne_id == campagne.id)
    )
    if (nombre or 0) >= parametres(request).activites_max_par_campagne:
        raise conflit("Cette campagne a atteint son nombre maximal d'activités.")
    activite = Activite(campagne_id=campagne.id, partage_partenaire=False)
    _remplir_activite(activite, donnees, ctx)
    session.add(activite)
    await session.flush()
    acces.tracer(
        session, ctx, request, "activite.creee", "activite", activite.id, {"campagne": reference}
    )
    await session.commit()
    return vues.activite(activite)


@routeur.patch("/activites/{activite_id}", summary="Corriger une activité, saisir son comptage")
async def modifier_une_activite(
    activite_id: UUID,
    donnees: ActiviteEntree,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    activite = await session.get(Activite, activite_id, with_for_update=True)
    if activite is None or not ctx.couvre(activite.campagne_id):
        raise introuvable("Activité inconnue")
    campagne = await acces.campagne_par_id(session, ctx, activite.campagne_id)
    acces.verifier_revision(activite, donnees.revision_attendue)
    acces.ouverte(campagne)
    _controler_activite(donnees)
    _remplir_activite(activite, donnees, ctx)
    if campagne.cycle in LANCEES and not activite.lieu:
        raise conflit("Une campagne lancée garde un lieu pour chaque activité.")
    activite.revision += 1
    acces.tracer(
        session,
        ctx,
        request,
        "activite.modifiee",
        "activite",
        activite.id,
        {"campagne": campagne.reference, "statut": activite.statut},
    )
    await session.commit()
    return vues.activite(activite)


# --- Contenus ---------------------------------------------------------------------------------

TEXTE_DU_CONTENU = (
    "titre",
    "format",
    "canal",
    "texte_publication",
    "mots_cles",
    "legendes",
    "comptes",
    "liens_comptes",
)


async def _contenu(
    session: AsyncSession, ctx: Contexte, contenu_id: UUID
) -> tuple[Contenu, Campagne]:
    contenu = await session.get(Contenu, contenu_id, with_for_update=True)
    if contenu is None or not ctx.couvre(contenu.campagne_id):
        raise introuvable("Contenu inconnu")
    return contenu, await acces.campagne_par_id(session, ctx, contenu.campagne_id)


def _controler_contenu(contenu: Contenu, campagne: Campagne) -> None:
    if contenu.lien:
        try:
            contenu.lien = liens.lien_public(contenu.lien)
        except liens.LienInvalide as exc:
            raise invalide(str(exc)) from exc
    pret = contenu.statut in (StatutContenu.PRET, StatutContenu.PUBLIE)
    if pret and not vues.contenu_approuve(contenu, campagne):
        raise invalide(
            "Un contenu prêt ou publié a les accords requis pour cette version : faites-le "
            "valider d'abord."
        )
    if contenu.statut == StatutContenu.PUBLIE and not contenu.lien:
        raise invalide("Un contenu publié a son lien de diffusion.")
    # Le calendrier : un contenu publié a son jour de diffusion (aujourd'hui, s'il n'est pas dit).
    aujourd_hui = horloge.aujourd_hui()
    if contenu.statut == StatutContenu.PUBLIE:
        contenu.publie_le = contenu.publie_le or aujourd_hui
        if contenu.publie_le > aujourd_hui:
            raise invalide("Le jour de diffusion d'un contenu publié n'est pas dans l'avenir.")
    else:
        contenu.publie_le = None


@routeur.get("/campagnes/{reference}/contenus", summary="Contenus de la campagne")
async def lister_les_contenus(
    reference: str,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> list[dict[str, Any]]:
    campagne = await acces.campagne(session, ctx, reference)
    contenus = await session.scalars(
        select(Contenu).where(Contenu.campagne_id == campagne.id).order_by(Contenu.id)
    )
    publies = (await diffusion.lire(session, [campagne])).jours
    return [vues.contenu(c, campagne, publies.get(c.id)) for c in contenus]


@routeur.post(
    "/campagnes/{reference}/contenus",
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter un contenu",
)
async def creer_un_contenu(
    reference: str,
    donnees: ContenuEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    acces.ouverte(campagne)
    contenu = Contenu(
        campagne_id=campagne.id,
        version=1,
        depose_par=ctx.compte_id,
        **donnees.model_dump(exclude={"revision_attendue"}),
    )
    _controler_contenu(contenu, campagne)
    session.add(contenu)
    await session.flush()
    acces.tracer(
        session, ctx, request, "contenu.cree", "contenu", contenu.id, {"campagne": reference}
    )
    await session.commit()
    return vues.contenu(contenu, campagne)


@routeur.patch("/contenus/{contenu_id}", summary="Corriger un contenu")
async def modifier_un_contenu(
    contenu_id: UUID,
    donnees: ContenuEntree,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    contenu, campagne = await _contenu(session, ctx, contenu_id)
    acces.verifier_revision(contenu, donnees.revision_attendue)
    acces.ouverte(campagne)
    if any(getattr(contenu, champ) != getattr(donnees, champ) for champ in TEXTE_DU_CONTENU):
        # Le texte change : nouvelle version, à faire valider de nouveau. Les offres déjà
        # publiées citent l'ancienne version et ne remettent plus ce texte aux bénévoles.
        contenu.version += 1
        contenu.valide_direction = contenu.valide_medical = False
        contenu.version_approuvee = contenu.approuve_le = contenu.approuve_par = None
    for champ, valeur in donnees.model_dump(exclude={"revision_attendue"}).items():
        setattr(contenu, champ, valeur)
    _controler_contenu(contenu, campagne)
    contenu.revision += 1
    acces.tracer(
        session,
        ctx,
        request,
        "contenu.modifie",
        "contenu",
        contenu.id,
        {"campagne": campagne.reference, "version": contenu.version},
    )
    await session.commit()
    return vues.contenu(contenu, campagne)


@routeur.post("/contenus/{contenu_id}/validation", summary="Valider (ou rouvrir) cette version")
async def valider_un_contenu(
    contenu_id: UUID,
    donnees: ValidationContenu,
    request: Request,
    ctx: Contexte = Depends(PILOTE),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    contenu, campagne = await _contenu(session, ctx, contenu_id)
    acces.verifier_revision(contenu, donnees.revision_attendue)
    acces.ouverte(campagne)
    if donnees.valide_direction:
        # Un texte validé se publie sans nouvel accord : le valider, c'est déjà le donner.
        if ctx.role != Role.PROPRIETAIRE and not ctx.publie:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Vos publications attendent l'accord du propriétaire : envoyez la mission, son "
                "texte sera validé avec elle.",
            )
        if not contenu.texte_publication:
            raise invalide("Écrivez le texte de publication avant de le valider.")
        if not donnees.reference:
            raise invalide("Citez la référence de la décision de validation.")
        if campagne.relecture_clinique_requise and not (
            donnees.valide_medical and donnees.relecteur
        ):
            raise invalide(
                "Cette campagne exige la relecture d'un professionnel désigné : nommez-le et "
                "consignez son accord."
            )
        contenu.version_approuvee = contenu.version
        contenu.approuve_le, contenu.approuve_par = horloge.maintenant(), ctx.compte_id
    else:
        # Réouverture : le texte n'est plus remis aux bénévoles tant qu'il n'est pas revalidé.
        contenu.version_approuvee = contenu.approuve_le = contenu.approuve_par = None
        if contenu.statut in (StatutContenu.PRET, StatutContenu.PUBLIE):
            contenu.statut, contenu.publie_le = StatutContenu.A_VALIDER, None
    contenu.valide_direction = donnees.valide_direction
    contenu.valide_medical = donnees.valide_medical and donnees.valide_direction
    contenu.relecteur, contenu.reference = donnees.relecteur, donnees.reference
    contenu.revision += 1
    acces.tracer(
        session,
        ctx,
        request,
        "contenu.valide" if donnees.valide_direction else "contenu.rouvert",
        "contenu",
        contenu.id,
        {"campagne": campagne.reference, "version": contenu.version},
    )
    await session.commit()
    return vues.contenu(contenu, campagne)
