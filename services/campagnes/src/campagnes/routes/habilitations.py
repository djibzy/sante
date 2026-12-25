"""Entrer dans Campagnes : mon contexte, la notice et ma demande d'espace, puis la décision du
propriétaire ou de la direction, les habilitations et le responsable de l'annuaire.

Une demande ne donne aucun droit avant une décision. Personne ne modifie son propre accès.
"""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from campagnes import acces, annuaire, horloge, referentiel, vues
from campagnes.acces import Contexte
from campagnes.charte import charte
from campagnes.models import Campagne, DemandeAcces, Membre, Profil, Reglage, Structure
from campagnes.notice import COORDONNEES, coordonnees, notice
from campagnes.referentiel import (
    COORDINATION,
    DOUBLE_CASQUETTE,
    FERMEES,
    LIBELLES_ROLE,
    ROLES_LOCAUX,
    Disponibilite,
    Espace,
    Role,
    StatutDemande,
    StatutMembre,
    TypeDemande,
)
from campagnes.routes import (
    COORDINATEUR,
    Limite,
    Recherche,
    conflit,
    contient,
    gestion_des_acces,
    introuvable,
    invalide,
    parametres,
)
from campagnes.schemas import (
    AVERTISSEMENT,
    DecisionEntree,
    DecisionsEntree,
    DemandeEntree,
    EditeurEntree,
    Habilitation,
    MembreModif,
    NoticeEntree,
    ProfilEntree,
)
from socle.db import session_db
from socle.limites import LimiteParCompte

routeur = APIRouter(prefix="/api/v1", tags=["accès"])
# Par compte : à une réunion de lancement, toute la salle partage la même connexion.
LIMITE_DEMANDES = Depends(LimiteParCompte("demandes-acces", nombre=10, secondes=600))
TENTATIVES_MAX = 20
FICHE_A_VERIFIER = (
    "Une fiche de l'annuaire porte déjà le numéro de ce compte. Ouvrez cette demande seule, "
    "comparez-la à la fiche (et rappelez la personne en cas de doute), puis choisissez sa fiche."
)
CHARGEMENT = (selectinload(Membre.campagnes), selectinload(Membre.structure))


@routeur.get("/moi", summary="Mon rôle, mon périmètre et l'état de ma demande")
async def moi(
    request: Request,
    ctx: Contexte = Depends(acces.contexte_sans_exigence),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    references: list[str] = []
    if ctx.campagnes:
        numeros = await session.scalars(
            select(Campagne.numero).where(Campagne.id.in_(ctx.campagnes)).order_by(Campagne.numero)
        )
        references = [f"CA-{n}" for n in numeros]
    editeur = await acces.editeur_annuaire(session)
    demande = None
    if ctx.role is None:
        demande = await session.scalar(
            select(DemandeAcces).where(DemandeAcces.compte_id == ctx.compte_id)
        )
    return {
        # Pour reconnaître, dans la file d'examen, sa propre ancienne demande : personne n'en
        # décide, mais son auteur peut la retirer.
        "compte_id": ctx.compte_id,
        "nom": ctx.nom,
        "role": ctx.role,
        "libelle_role": LIBELLES_ROLE[ctx.role] if ctx.role else "",
        "toutes_campagnes": ctx.toutes_campagnes,
        "campagnes": references,
        "gere_les_acces": ctx.gere_les_acces,
        # Les espaces qui s'ouvrent à lui dans une campagne, dans l'ordre des écrans.
        "espaces": [e for e in Espace if ctx.ouvre(e)],
        # Membre de l'équipe lié à sa propre fiche : il a aussi l'espace du bénévole.
        "casquette_benevole": ctx.casquette_benevole,
        "editeur_annuaire": editeur is not None and editeur == ctx.compte_id,
        "annuaire_sans_editeur": editeur is None if ctx.role in COORDINATION else None,
        "demande": await _ma_demande(session, demande) if demande else None,
        "avertissement": AVERTISSEMENT,
        # La session a-t-elle été ouverte avec le second code ? Et le faut-il pour ce rôle ?
        "second_facteur": ctx.second_facteur,
        "second_facteur_manquant": acces.second_code_manquant(ctx, parametres(request)),
    }


@routeur.get("/referentiel", summary="Listes fermées : états, disponibilités, catalogue digital")
async def lire_referentiel(_: Contexte = Depends(acces.contexte)) -> dict[str, Any]:
    def liste(libelles: dict[Any, str]) -> list[dict[str, str]]:
        return [{"cle": str(k.value), "libelle": v} for k, v in libelles.items()]

    return {
        "modes": [m.value for m in referentiel.Mode],
        "cycles": liste(referentiel.LIBELLES_CYCLE),
        "statuts_activite": liste(referentiel.LIBELLES_ACTIVITE),
        "statuts_contenu": liste(referentiel.LIBELLES_CONTENU),
        "disponibilites": liste(referentiel.LIBELLES_DISPONIBILITE),
        "statuts_mission": liste(referentiel.LIBELLES_MISSION),
        "presences": liste(referentiel.LIBELLES_PRESENCE),
        "types_demande": liste(referentiel.LIBELLES_TYPE_DEMANDE),
        "roles": [{"cle": r.value, "libelle": LIBELLES_ROLE[r]} for r in ROLES_LOCAUX],
        "motifs_revue": liste(referentiel.LIBELLES_MOTIF),
        "formats": referentiel.FORMATS,
        "mesures": referentiel.MESURES,
        "reseaux": [
            {
                "cle": cle,
                "nom": referentiel.nom_reseau(cle),
                "formats": {
                    f: referentiel.mesures_admises(cle, f)
                    for f in referentiel.RESEAUX[cle]["formats"]  # type: ignore[attr-defined]
                },
            }
            for cle in referentiel.RESEAUX
        ],
        "petit_nombre": "moins de 5",
        "avertissement": AVERTISSEMENT,
    }


# --- Ma demande d'espace --------------------------------------------------------------------


async def _demande(
    session: AsyncSession, compte_id: UUID, verrou: bool = False
) -> DemandeAcces | None:
    requete = select(DemandeAcces).where(DemandeAcces.compte_id == compte_id)
    return await session.scalar(requete.with_for_update() if verrou else requete)


async def _blocage(session: AsyncSession, ctx: Contexte, demande: DemandeAcces | None) -> str:
    if ctx.role:
        return "Votre espace est déjà actif."
    if await session.scalar(select(Membre.id).where(Membre.compte_id == ctx.compte_id)):
        return (
            "Un accès est déjà enregistré pour ce compte. Contactez la direction pour vérifier "
            "sa réactivation ou son échéance."
        )
    if demande and demande.statut == StatutDemande.APPROUVEE:
        return "Cette demande a déjà été acceptée. Contactez la direction pour vérifier l'accès."
    if demande and demande.tentative >= TENTATIVES_MAX:
        return "Cette demande ne peut plus être renvoyée. Contactez la direction."
    return ""


async def _recrutements(session: AsyncSession) -> list[Campagne]:
    """Les campagnes proposées à qui demande un espace de bénévole."""
    return list(
        await session.scalars(
            select(Campagne)
            .where(Campagne.recrutement_ouvert, Campagne.cycle.not_in(FERMEES))
            .order_by(Campagne.numero)
        )
    )


async def _campagnes_nommees(
    session: AsyncSession, demandes: list[DemandeAcces]
) -> dict[UUID, Campagne]:
    identifiants = {d.campagne_id for d in demandes if d.campagne_id}
    if not identifiants:
        return {}
    campagnes = await session.scalars(select(Campagne).where(Campagne.id.in_(identifiants)))
    return {c.id: c for c in campagnes}


async def _ma_demande(session: AsyncSession, demande: DemandeAcces) -> dict[str, Any]:
    nommees = await _campagnes_nommees(session, [demande])
    nommee = nommees.get(demande.campagne_id) if demande.campagne_id else None
    return vues.demande(demande, propre=True, campagne_=nommee)


@routeur.get("/demande", summary="La notice à lire, et ma demande si elle existe")
async def lire_ma_demande(
    request: Request,
    ctx: Contexte = Depends(acces.contexte),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    demande = await _demande(session, ctx.compte_id)
    motif = await _blocage(session, ctx, demande)
    return {
        "notice": notice(parametres(request), await coordonnees(session, parametres(request))),
        "charte": charte(parametres(request)),
        # Le numéro du compte : celui que la direction rappellera, et celui de la future fiche.
        "telephone": ctx.telephone,
        "campagnes_ouvertes": [
            {
                "reference": c.reference,
                "nom": c.nom,
                "identite": vues.identite(c),
                "commune": c.commune,
                "debut_le": c.debut_le,
                "fin_le": c.fin_le,
            }
            for c in await _recrutements(session)
        ],
        "demande": await _ma_demande(session, demande) if demande else None,
        "peut_demander": not motif,
        "motif": motif,
    }


async def _controler_la_demande(
    session: AsyncSession, request: Request, donnees: DemandeEntree
) -> tuple[Campagne | None, dict[str, str]]:
    """La campagne nommée (son recrutement doit être ouvert) et, pour un bénévole, les
    engagements pris : fiche proposée, majorité déclarée, charte lue dans sa version actuelle."""
    campagne = None
    if donnees.campagne:
        numero = acces.numero(donnees.campagne)
        campagne = next((c for c in await _recrutements(session) if c.numero == numero), None)
        if campagne is None:
            raise conflit("Cette campagne ne recrute pas en ce moment.")
    engagements = {"version": "", "empreinte": ""}
    if donnees.type == TypeDemande.BENEVOLE:
        if donnees.fiche is None:
            raise invalide("Indiquez votre prénom, votre nom et vos disponibilités.")
        dispos = donnees.fiche.disponibilites
        if len(set(dispos)) != len(dispos) or (
            Disponibilite.INDISPONIBLE in dispos and len(dispos) > 1
        ):
            raise invalide("Choisissez des disponibilités cohérentes dans la liste proposée.")
        if not donnees.majeur:
            raise invalide("Un espace de bénévole se demande à partir de 18 ans.")
        lue = charte(parametres(request))
        if (donnees.charte_version, donnees.charte_empreinte) != (lue["version"], lue["empreinte"]):
            raise conflit("La charte du bénévole a changé : relisez-la avant d'envoyer.")
        engagements = {"version": lue["version"], "empreinte": lue["empreinte"]}
    elif donnees.fiche is not None:
        raise invalide("Seul un bénévole propose une fiche.")
    return campagne, engagements


@routeur.post(
    "/demande",
    summary="Demander mon espace, après lecture de la notice",
    dependencies=[LIMITE_DEMANDES],
)
async def envoyer_ma_demande(
    donnees: DemandeEntree,
    request: Request,
    ctx: Contexte = Depends(acces.contexte),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    demande = await _demande(session, ctx.compte_id, verrou=True)
    motif = await _blocage(session, ctx, demande)
    if motif:
        raise conflit(motif)
    lue = notice(parametres(request), await coordonnees(session, parametres(request)))
    if (donnees.notice_version, donnees.notice_empreinte) != (lue["version"], lue["empreinte"]):
        raise conflit("La notice a changé : relisez-la avant d'envoyer votre demande.")
    campagne, engagements = await _controler_la_demande(session, request, donnees)
    maintenant = horloge.maintenant()
    if demande is None:
        demande = DemandeAcces(compte_id=ctx.compte_id, nom=donnees.nom, type=donnees.type)
        session.add(demande)
    else:
        acces.verifier_revision(demande, donnees.revision_attendue)
        if demande.statut == StatutDemande.REFUSEE:
            demande.tentative += 1
            demande.statut = StatutDemande.EN_ATTENTE
            demande.decide_par = demande.decide_le = None
            demande.note_decision = ""
        demande.revision += 1
    demande.nom, demande.type, demande.localite = donnees.nom, donnees.type, donnees.localite
    if donnees.fiche:
        # Pour un bénévole, le nom de la demande est celui de sa fiche.
        demande.nom = f"{donnees.fiche.prenom} {donnees.fiche.nom}"[:120]
        demande.localite = donnees.localite or donnees.fiche.zone
    demande.campagne_id = campagne.id if campagne else None
    demande.telephone = ctx.telephone  # lu dans le jeton, jamais saisi
    demande.fiche = donnees.fiche.model_dump(mode="json") if donnees.fiche else None
    demande.majorite_declaree = donnees.type == TypeDemande.BENEVOLE and donnees.majeur
    demande.charte_version = engagements["version"]
    demande.charte_empreinte = engagements["empreinte"]
    demande.notice_version = lue["version"]
    demande.notice_empreinte = lue["empreinte"]
    demande.consenti_le = maintenant
    await session.flush()
    acces.tracer(
        session,
        ctx,
        request,
        "demande.envoyee",
        "demande",
        demande.id,
        {
            "type": demande.type,
            "tentative": demande.tentative,
            "notice": lue["version"],
            "charte": demande.charte_version,
            "campagne": campagne.reference if campagne else "",
        },
    )
    await session.commit()
    return vues.demande(demande, propre=True, campagne_=campagne)


@routeur.post(
    "/demande/retrait",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer ma demande : elle est effacée",
)
async def retirer_ma_demande(
    request: Request,
    ctx: Contexte = Depends(acces.contexte),
    session: AsyncSession = Depends(session_db),
) -> None:
    demande = await _demande(session, ctx.compte_id, verrou=True)
    if demande is None:
        raise introuvable("Aucune demande à retirer")
    if demande.statut == StatutDemande.APPROUVEE:
        raise conflit("Votre accès est actif : demandez son retrait à la direction.")
    acces.tracer(session, ctx, request, "demande.retiree", "demande", demande.id)
    await session.delete(demande)
    await session.commit()


# --- Décisions et habilitations ---------------------------------------------------------------


async def _membre(session: AsyncSession, membre_id: UUID, verrou: bool = False) -> Membre:
    requete = (
        select(Membre)
        .where(Membre.id == membre_id)
        .options(*CHARGEMENT)
        .execution_options(populate_existing=True)
    )
    membre = await session.scalar(requete.with_for_update(of=Membre) if verrou else requete)
    if membre is None:
        raise introuvable("Accès inconnu")
    return membre


async def _habiliter(
    session: AsyncSession,
    ctx: Contexte,
    membre: Membre | None,
    compte_id: UUID,
    nom: str,
    habilitation: Habilitation,
) -> Membre:
    """Vérifie l'habilitation demandée et l'applique à un accès nouveau ou existant."""
    if habilitation.role not in ROLES_LOCAUX:
        raise invalide("Le rôle de propriétaire se donne dans le service Comptes.")
    campagnes: list[Campagne] = []
    if habilitation.campagnes:
        numeros = {acces.numero(reference) for reference in habilitation.campagnes}
        campagnes = list(
            await session.scalars(select(Campagne).where(Campagne.numero.in_(numeros)))
        )
        if len(campagnes) != len(numeros):
            raise invalide("Une campagne du périmètre est inconnue.")
    nominatif = habilitation.role in (Role.BENEVOLE, Role.PARTENAIRE)
    if nominatif and (habilitation.toutes_campagnes or not campagnes):
        raise invalide("Un bénévole ou un partenaire reçoit des campagnes nommées, jamais toutes.")
    if not habilitation.toutes_campagnes and not campagnes:
        raise invalide("Choisissez au moins une campagne, ou toutes les campagnes.")
    if habilitation.expire_le and habilitation.expire_le <= horloge.maintenant():
        raise invalide("L'échéance doit être dans le futur.")
    if habilitation.espaces and habilitation.role != Role.DIRECTION:
        raise invalide("Seul un membre de la direction se limite à certains espaces.")
    # Les cinq espaces, c'est la direction entière : rien à limiter.
    espaces = [e for e in Espace if e in habilitation.espaces]
    if len(espaces) == len(Espace):
        espaces = []
    if (
        espaces
        and Espace.BENEVOLES not in espaces
        and compte_id == await acces.editeur_annuaire(session)
    ):
        raise conflit("Ce membre tient l'annuaire : gardez-lui l'espace Bénévoles.")
    structure_id = profil_id = None
    if habilitation.role == Role.PARTENAIRE:
        if habilitation.structure_id is None or habilitation.profil_id is not None:
            raise invalide("Un partenaire est rattaché à une structure, et à elle seule.")
        if await session.get(Structure, habilitation.structure_id) is None:
            raise invalide("Structure inconnue.")
        structure_id = habilitation.structure_id
    elif habilitation.role == Role.BENEVOLE:
        if habilitation.profil_id is None or habilitation.structure_id is not None:
            raise invalide("Un bénévole est rattaché à sa fiche de l'annuaire, et à elle seule.")
        profil_id = await _fiche_a_lier(session, compte_id, habilitation.profil_id)
    elif habilitation.role in DOUBLE_CASQUETTE:
        # Double casquette : la direction ou le responsable des bénévoles peut aussi publier et
        # rendre ses missions comme un bénévole, une fois lié à sa propre fiche (facultatif).
        if habilitation.structure_id is not None:
            raise invalide("Ce rôle ne se rattache pas à une structure.")
        if habilitation.profil_id is not None:
            profil_id = await _fiche_a_lier(session, compte_id, habilitation.profil_id)
    elif habilitation.structure_id or habilitation.profil_id:
        raise invalide("Ce rôle ne se rattache ni à une structure ni à une fiche de bénévole.")

    if membre is None:
        membre = await session.scalar(
            select(Membre).where(Membre.compte_id == compte_id).options(*CHARGEMENT)
        )
    if membre is None:
        membre = Membre(compte_id=compte_id, cree_par=ctx.compte_id, campagnes=[])
        session.add(membre)
    membre.nom = nom or membre.nom
    membre.role = habilitation.role
    membre.toutes_campagnes = habilitation.toutes_campagnes
    membre.campagnes = [] if habilitation.toutes_campagnes else campagnes
    membre.structure_id, membre.profil_id = structure_id, profil_id
    membre.espaces = [e.value for e in espaces]
    membre.statut = StatutMembre.ACTIF
    membre.expire_le = habilitation.expire_le
    await session.flush()
    return membre


async def _fiche_a_lier(session: AsyncSession, compte_id: UUID, profil_id: UUID) -> UUID:
    """La fiche de l'annuaire à lier à ce compte : approuvée, et liée à aucun autre compte."""
    profil = await session.get(Profil, profil_id)
    if profil is None or profil.statut_demande != StatutDemande.APPROUVEE:
        raise invalide("La fiche du bénévole doit exister et être approuvée.")
    deja = await session.scalar(
        select(Membre.id).where(
            Membre.profil_id == profil.id,
            Membre.statut == StatutMembre.ACTIF,
            Membre.compte_id != compte_id,
        )
    )
    if deja:
        raise conflit("Cette fiche est déjà liée à un autre compte.")
    return profil.id


def _details(membre: Membre) -> dict[str, Any]:
    return {
        "role_donne": membre.role,
        "toutes_campagnes": membre.toutes_campagnes,
        "campagnes": sorted(c.reference for c in membre.campagnes),
        "espaces": list(membre.espaces),
    }


async def _vues_demandes(
    session: AsyncSession, demandes: list[DemandeAcces]
) -> list[dict[str, Any]]:
    """Pour qui examine : chaque demande avec sa campagne et la fiche de l'annuaire qui porte le
    numéro du compte (un bénévole déjà connu, une liste importée)."""
    nommees = await _campagnes_nommees(session, demandes)
    fiches = await annuaire.par_numero(
        session,
        (
            d.telephone
            for d in demandes
            if d.type == TypeDemande.BENEVOLE and d.statut == StatutDemande.EN_ATTENTE
        ),
    )
    return [
        vues.demande(
            d,
            campagne_=nommees.get(d.campagne_id) if d.campagne_id else None,
            trouvee=fiches.get(d.telephone) if d.type == TypeDemande.BENEVOLE else None,
        )
        for d in demandes
    ]


@routeur.get("/admin/demandes", summary="Demandes d'espace, page par page")
async def lister_les_demandes(
    statut: StatutDemande | None = None,
    type: TypeDemande | None = None,  # noqa: A002 - le nom du paramètre d'URL
    campagne: str = Query("", max_length=20),
    q: Recherche = "",
    apres: UUID | None = None,
    limite: Limite = 25,
    _: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """Les demandes en attente se lisent dans l'ordre d'arrivée : la première arrivée est la
    première examinée. Les autres, de la plus récente à la plus ancienne."""
    file_d_attente = statut == StatutDemande.EN_ATTENTE
    requete = select(DemandeAcces).limit(limite + 1)
    if file_d_attente:
        requete = requete.order_by(DemandeAcces.id)
        if apres:
            requete = requete.where(DemandeAcces.id > apres)
    else:
        requete = requete.order_by(DemandeAcces.id.desc())
        if apres:
            requete = requete.where(DemandeAcces.id < apres)
    if statut:
        requete = requete.where(DemandeAcces.statut == statut)
    if type:
        requete = requete.where(DemandeAcces.type == type)
    if campagne:
        requete = requete.where(
            DemandeAcces.campagne_id.in_(
                select(Campagne.id).where(Campagne.numero == acces.numero(campagne))
            )
        )
    if q.strip():
        requete = requete.where(DemandeAcces.nom.ilike(contient(q.strip()), escape="\\"))
    demandes = list(await session.scalars(requete))
    page = demandes[:limite]
    en_attente = await session.scalar(
        select(func.count())
        .select_from(DemandeAcces)
        .where(DemandeAcces.statut == StatutDemande.EN_ATTENTE)
    )
    return {
        "demandes": await _vues_demandes(session, page),
        "suivant": page[-1].id if len(demandes) > limite else None,
        "en_attente": en_attente or 0,
    }


async def _fiche_du_benevole(
    session: AsyncSession,
    ctx: Contexte,
    request: Request,
    demande: DemandeAcces,
    profil_id: UUID | None,
    creer: bool,
) -> UUID | None:
    """La fiche à lier au compte accepté comme bénévole.

    Celle que la décision nomme, sinon — si la décision le demande — une fiche créée à partir de
    la demande. Créer ou approuver une fiche reste l'acte du responsable de l'annuaire.

    Une fiche de l'annuaire qui porte le numéro du compte n'est jamais liée d'office : ce numéro
    n'est pas vérifié par SMS (D31), et quelqu'un qui aurait créé un compte avec le numéro d'un
    bénévole importé recevrait sa fiche. Elle se lie seulement si la décision la nomme, après
    que la personne qui examine a comparé la demande à la fiche ; tant qu'elle existe, aucune
    autre fiche n'est créée pour ce numéro (pas de doublon)."""
    if profil_id is None:
        connue = (await annuaire.par_numero(session, [demande.telephone])).get(demande.telephone)
        if connue is not None:
            raise conflit(FICHE_A_VERIFIER)
    if profil_id is not None:
        fiche = await session.get(Profil, profil_id, with_for_update=True)
        if fiche is not None and fiche.statut_demande == StatutDemande.EN_ATTENTE:
            # Accepter le bénévole, c'est aussi retenir sa fiche : le responsable de l'annuaire.
            await acces.exiger_editeur(session, ctx)
            fiche.statut_demande = StatutDemande.APPROUVEE
            fiche.revision += 1
            acces.tracer(
                session, ctx, request, "profil.modifie", "profil", fiche.id,
                {"statut": fiche.statut_demande},
            )  # fmt: skip
        return profil_id
    if not creer:
        return None
    if not demande.fiche:
        raise invalide("Cette demande ne propose pas de fiche : créez-la dans l'annuaire.")
    await acces.exiger_editeur(session, ctx)
    proposee = demande.fiche
    try:
        donnees = ProfilEntree(
            prenom=proposee.get("prenom", ""),
            nom=proposee.get("nom", ""),
            telephone=demande.telephone,
            zone=proposee.get("zone", ""),
            disponibilites=proposee.get("disponibilites", []),
            statut_demande=StatutDemande.APPROUVEE,
        )
    except ValidationError as exc:
        raise invalide("La fiche proposée est incomplète : créez-la dans l'annuaire.") from exc
    fiche = await annuaire.creer(
        session, ctx, request, parametres(request), donnees, origine="demande"
    )
    return fiche.id


async def _accepter(
    session: AsyncSession,
    ctx: Contexte,
    request: Request,
    demande: DemandeAcces,
    habilitation: Habilitation,
    creer_fiche: bool,
) -> Membre:
    if habilitation.role == Role.BENEVOLE:
        profil_id = await _fiche_du_benevole(
            session, ctx, request, demande, habilitation.profil_id, creer_fiche
        )
        habilitation = habilitation.model_copy(update={"profil_id": profil_id})
    elif creer_fiche:
        raise invalide("Seul un bénévole a une fiche dans l'annuaire.")
    membre = await _habiliter(session, ctx, None, demande.compte_id, demande.nom, habilitation)
    demande.statut, demande.membre_id = StatutDemande.APPROUVEE, membre.id
    return membre


def _examinable(ctx: Contexte, demande: DemandeAcces | None, attendue: int) -> DemandeAcces:
    if demande is None:
        raise introuvable("Demande inconnue")
    acces.verifier_revision(demande, attendue)
    if demande.statut != StatutDemande.EN_ATTENTE:
        raise conflit("Cette demande a déjà reçu une décision.")
    if demande.compte_id == ctx.compte_id:
        raise acces.refuser("Personne ne décide de sa propre demande.")
    return demande


@routeur.post("/admin/demandes/{demande_id}/decision", summary="Accepter ou refuser une demande")
async def decider(
    demande_id: UUID,
    donnees: DecisionEntree,
    request: Request,
    ctx: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    demande = _examinable(
        ctx,
        await session.get(DemandeAcces, demande_id, with_for_update=True),
        donnees.revision_attendue,
    )
    details: dict[str, Any] = {}
    if donnees.action == "approuver":
        if donnees.habilitation is None:
            raise invalide("Précisez le rôle et les campagnes accordés.")
        membre = await _accepter(
            session, ctx, request, demande, donnees.habilitation, donnees.creer_fiche
        )
        details = _details(membre)
    else:
        demande.statut = StatutDemande.REFUSEE
    demande.revision += 1
    demande.decide_par, demande.decide_le = ctx.compte_id, horloge.maintenant()
    demande.note_decision = donnees.note
    acces.tracer(session, ctx, request, f"demande.{demande.statut}", "demande", demande.id, details)
    await session.commit()
    return (await _vues_demandes(session, [demande]))[0]


@routeur.post("/admin/demandes/decisions", summary="Accepter plusieurs bénévoles d'un coup")
async def decider_en_lot(
    donnees: DecisionsEntree,
    request: Request,
    ctx: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """Chaque demande de bénévole choisie est acceptée sur sa campagne (ou sur celles nommées
    ici), avec une fiche créée à partir de sa demande. Une demande dont le numéro est déjà dans
    l'annuaire est rendue : elle s'examine seule (voir `_fiche_du_benevole`). Une demande qui ne
    passe pas est rendue avec sa raison ; les autres entrent."""
    voulues = {d.id: d.revision_attendue for d in donnees.demandes}
    demandes = list(
        await session.scalars(
            select(DemandeAcces)
            .where(DemandeAcces.id.in_(voulues))
            .order_by(DemandeAcces.id)
            .with_for_update()
        )
    )
    nommees = await _campagnes_nommees(session, demandes)
    acceptees: list[UUID] = []
    refus: list[dict[str, Any]] = []
    for demande in demandes:
        try:
            async with session.begin_nested():
                _examinable(ctx, demande, voulues[demande.id])
                if demande.type != TypeDemande.BENEVOLE:
                    raise invalide("Seules les demandes de bénévoles s'acceptent en lot.")
                references = list(donnees.campagnes)
                if not references and demande.campagne_id in nommees:
                    references = [nommees[demande.campagne_id].reference]
                if not references:
                    raise invalide("Cette demande ne nomme pas de campagne : choisissez-en une.")
                membre = await _accepter(
                    session,
                    ctx,
                    request,
                    demande,
                    Habilitation(role=Role.BENEVOLE, campagnes=references),
                    creer_fiche=True,
                )
                demande.revision += 1
                demande.decide_par, demande.decide_le = ctx.compte_id, horloge.maintenant()
                acces.tracer(
                    session, ctx, request, "demande.approuvee", "demande", demande.id,
                    {**_details(membre), "lot": True},
                )  # fmt: skip
        except HTTPException as exc:
            await session.refresh(demande)
            detail = exc.detail
            motif = detail.get("message", "") if isinstance(detail, dict) else str(detail)
            refus.append({"id": demande.id, "nom": demande.nom, "motif": motif})
            continue
        acceptees.append(demande.id)
    for inconnue in voulues.keys() - {d.id for d in demandes}:
        refus.append({"id": inconnue, "nom": "", "motif": "Demande inconnue"})
    await session.commit()
    return {"acceptees": acceptees, "refus": refus}


@routeur.get("/admin/membres", summary="Les accès donnés, page par page")
async def lister_les_membres(
    q: Recherche = "",
    role: Role | None = None,
    coordination: bool = False,
    apres: UUID | None = None,
    limite: Limite = 25,
    _: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """`coordination` : seulement les accès actifs de direction ou de responsable des bénévoles
    (ceux qui peuvent tenir l'annuaire)."""
    requete = select(Membre).options(*CHARGEMENT).order_by(Membre.id).limit(limite + 1)
    if q.strip():
        requete = requete.where(Membre.nom.ilike(contient(q.strip()), escape="\\"))
    if role:
        requete = requete.where(Membre.role == role)
    if coordination:
        requete = requete.where(
            Membre.role.in_([Role.DIRECTION, Role.RESPONSABLE]),
            Membre.statut == StatutMembre.ACTIF,
        )
    if apres:
        requete = requete.where(Membre.id > apres)
    membres = list(await session.scalars(requete))
    page = membres[:limite]
    return {
        "membres": [vues.membre(m) for m in page],
        "suivant": page[-1].id if len(membres) > limite else None,
    }


@routeur.patch("/admin/membres/{membre_id}", summary="Changer un rôle ou un périmètre")
async def modifier_un_membre(
    membre_id: UUID,
    donnees: MembreModif,
    request: Request,
    ctx: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    membre = await _membre(session, membre_id, verrou=True)
    if membre.compte_id == ctx.compte_id:
        raise acces.refuser("Personne ne modifie son propre accès.")
    if donnees.role not in COORDINATION and membre.compte_id == await acces.editeur_annuaire(
        session
    ):
        raise conflit("Ce membre tient l'annuaire : nommez d'abord un autre responsable.")
    await _habiliter(session, ctx, membre, membre.compte_id, membre.nom, donnees)
    acces.tracer(session, ctx, request, "membre.modifie", "membre", membre.id, _details(membre))
    await session.commit()
    return vues.membre(await _membre(session, membre_id))


@routeur.post("/admin/membres/{membre_id}/retrait", summary="Retirer un accès")
async def retirer_un_membre(
    membre_id: UUID,
    request: Request,
    ctx: Contexte = Depends(gestion_des_acces),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    membre = await _membre(session, membre_id, verrou=True)
    if membre.compte_id == ctx.compte_id:
        raise acces.refuser("Personne ne retire son propre accès.")
    if membre.compte_id == await acces.editeur_annuaire(session):
        raise conflit("Ce membre tient l'annuaire : nommez d'abord un autre responsable.")
    membre.statut = StatutMembre.RETIRE
    acces.tracer(session, ctx, request, "membre.retire", "membre", membre.id)
    await session.commit()
    return vues.membre(await _membre(session, membre_id))


# --- Le responsable de l'annuaire ---------------------------------------------------------------


@routeur.get("/admin/editeur-annuaire", summary="Qui tient l'annuaire des bénévoles")
async def lire_l_editeur(
    ctx: Contexte = Depends(COORDINATEUR), session: AsyncSession = Depends(session_db)
) -> dict[str, Any]:
    reglage = await session.get(Reglage, acces.EDITEUR)
    valeur = reglage.valeur if reglage else {}
    return {
        "defini": bool(valeur.get("compte_id")),
        "nom": valeur.get("nom", ""),
        "moi": valeur.get("compte_id") == str(ctx.compte_id),
    }


@routeur.put("/admin/editeur-annuaire", summary="Nommer le seul compte qui modifie l'annuaire")
async def nommer_l_editeur(
    donnees: EditeurEntree,
    request: Request,
    ctx: Contexte = Depends(acces.exiger(Role.PROPRIETAIRE)),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    if donnees.membre_id is None:
        compte_id, nom = ctx.compte_id, ctx.nom
    else:
        membre = await _membre(session, donnees.membre_id)
        expire = membre.expire_le and membre.expire_le <= horloge.maintenant()
        if membre.statut != StatutMembre.ACTIF or expire or membre.role not in COORDINATION:
            raise invalide("Le responsable de l'annuaire a un accès actif de coordination.")
        if membre.espaces and Espace.BENEVOLES not in membre.espaces:
            raise invalide("Ce membre n'a pas l'espace Bénévoles : donnez-le-lui d'abord.")
        compte_id, nom = membre.compte_id, membre.nom
    reglage = await session.get(Reglage, acces.EDITEUR, with_for_update=True)
    ancien = reglage.valeur.get("compte_id", "") if reglage else ""
    valeur = {"compte_id": str(compte_id), "nom": nom}
    if reglage is None:
        session.add(Reglage(cle=acces.EDITEUR, valeur=valeur))
    else:
        reglage.valeur = valeur
    acces.tracer(
        session,
        ctx,
        request,
        "annuaire.editeur",
        "reglage",
        acces.EDITEUR,
        {"avant": ancien, "apres": str(compte_id)},
    )
    await session.commit()
    return {"defini": True, "nom": nom, "moi": compte_id == ctx.compte_id}


# --- Le responsable du traitement et le contact cités par la notice ------------------------------


@routeur.get("/admin/notice", summary="Le responsable et le contact cités par la notice")
async def lire_les_coordonnees(
    request: Request,
    ctx: Contexte = Depends(acces.exiger(Role.PROPRIETAIRE)),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    lue = notice(parametres(request), await coordonnees(session, parametres(request)))
    return {cle: lue[cle] for cle in ("responsable", "contact", "a_valider")}


@routeur.put("/admin/notice", summary="Régler le responsable et le contact cités par la notice")
async def regler_les_coordonnees(
    donnees: NoticeEntree,
    request: Request,
    ctx: Contexte = Depends(acces.exiger(Role.PROPRIETAIRE)),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    valeur = {"responsable": donnees.responsable.strip(), "contact": donnees.contact.strip()}
    reglage = await session.get(Reglage, COORDONNEES, with_for_update=True)
    if reglage is None:
        session.add(Reglage(cle=COORDONNEES, valeur=valeur))
    else:
        reglage.valeur = valeur
    # La notice change, donc sa version lue : une demande en cours la fera relire.
    acces.tracer(session, ctx, request, "notice.coordonnees", "reglage", COORDONNEES)
    await session.commit()
    return await lire_les_coordonnees(request, ctx, session)
