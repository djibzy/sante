"""Missions digitales : le plan d'un jour, ses offres, le choix du bénévole, son relevé de
compteurs et la relecture de la direction.

Ce sont des déclarations de bénévoles sur leurs propres publications : aucune connexion aux
réseaux, aucun mot de passe ; une capture d'écran peut être jointe en preuve
(`routes.captures`). « Déclaré » n'est pas « relu » ; un relevé
remplace le précédent (les compteurs sont cumulatifs) ; une publication ne compte qu'une fois.
"""

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from campagnes import acces, capacite, fichiers, horloge, liens, vues
from campagnes.acces import Contexte
from campagnes.comptages import PETIT, Cumul
from campagnes.config import ParametresCampagnes
from campagnes.models import (
    Affectation,
    Campagne,
    Contenu,
    Fichier,
    ObjectifDigital,
    OffreDigitale,
    PlanDigital,
    Profil,
    ReleveDigital,
    Structure,
)
from campagnes.referentiel import (
    FORMATS,
    LIBELLES_ROLE,
    MESURES,
    Genre,
    ModeChoix,
    MotifRevue,
    Presence,
    Reponse,
    Role,
    StatutContenu,
    StatutMission,
    StatutPlan,
    StatutReleve,
    mesures_admises,
    nom_reseau,
)
from campagnes.schemas import (
    TOUS_LES_RESEAUX,
    ChoixEntree,
    ObjectifsEntree,
    OffreEntree,
    PlanEntree,
    PublicationEntree,
    ReleveEntree,
    RevueEntree,
)

AVEC_OFFRES = selectinload(PlanDigital.offres).selectinload(OffreDigitale.contenu)
INDISPONIBLE = "Ces offres ne sont plus disponibles."
JOUR_PASSE = "Ce jour est passé : choisissez une publication d'aujourd'hui ou d'un jour à venir."
# « 22 h », dans les messages qui citent l'heure de fermeture par défaut.
HEURE_FERMETURE = f"{vues.HEURE_FERMETURE.hour} h"
TROP_TARD = f"Il est plus de {HEURE_FERMETURE} : cette mission se fermerait aussitôt."
# Avance admise sur l'horloge d'un téléphone qui déclare ses compteurs.
AVANCE_TOLEREE = timedelta(minutes=10)


def _invalide(message: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message)


def _conflit(message: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, message)


def _utc(instant: datetime) -> datetime:
    """Une heure sans fuseau est lue à l'heure du Mali, qui est l'heure UTC."""
    return instant.replace(tzinfo=UTC) if instant.tzinfo is None else instant.astimezone(UTC)


def _se_fermerait_aussitot(dernier: date, ferme: datetime | None) -> bool:
    """Une mission sans heure de fermeture, dont le dernier jour est aujourd'hui, publiée après
    l'heure de fermeture par défaut : les bénévoles ne la verraient jamais ouverte."""
    return (
        ferme is None
        and dernier == horloge.aujourd_hui()
        and horloge.maintenant() >= datetime.combine(dernier, vues.HEURE_FERMETURE, tzinfo=UTC)
    )


def _instant_en_clair(instant: datetime) -> str:
    """« le 14/12 à 18:00 », à l'heure du Mali (UTC)."""
    utc = instant.astimezone(UTC)
    return f"le {utc:%d/%m} à {utc:%H:%M}"


async def plans(
    session: AsyncSession, campagne_id: UUID, *statuts: StatutPlan, depuis: date | None = None
) -> list[PlanDigital]:
    requete = (
        select(PlanDigital)
        .where(PlanDigital.campagne_id == campagne_id)
        .options(AVEC_OFFRES)
        .order_by(PlanDigital.jour)
    )
    if statuts:
        requete = requete.where(PlanDigital.statut.in_(statuts))
    if depuis:
        # Une mission de longue durée commencée avant `depuis` et toujours en cours en fait partie.
        requete = requete.where(func.coalesce(PlanDigital.fin, PlanDigital.jour) >= depuis)
    return list(await session.scalars(requete))


def vue_plan(plan: PlanDigital, campagne: Campagne, *, equipe: bool) -> dict[str, Any]:
    offres = [vues.offre(o, o.contenu, campagne, equipe=equipe) for o in plan.offres]
    return vues.plan(plan, offres)


# --- Le plan et ses offres (direction) ----------------------------------------------------------


async def publie_seul(session: AsyncSession, ctx: Contexte, campagne: Campagne) -> bool:
    """Le propriétaire publie sans accord. Un membre de la direction aussi, s'il en a reçu le
    droit dans l'espace de gestion (`Contexte.publie`) et sauf si l'organisation qui porte la
    campagne demande l'accord du propriétaire (`Structure.validation_proprietaire`). Un
    partenaire (une chaîne) passe toujours par l'accord du propriétaire."""
    if ctx.role == Role.PROPRIETAIRE:
        return True
    if ctx.role != Role.DIRECTION or not ctx.publie:
        return False
    if campagne.structure_id is None:
        return True
    return not await session.scalar(
        select(Structure.validation_proprietaire).where(Structure.id == campagne.structure_id)
    )


async def enregistrer_plan(
    session: AsyncSession,
    campagne: Campagne,
    plan: PlanDigital | None,
    donnees: PlanEntree,
    *,
    sans_accord: bool = True,
) -> PlanDigital:
    """`sans_accord` faux : l'auteur ne publie pas seul ; une mission qui n'était pas déjà
    publiée et qui porte un texte nouveau ou modifié attend l'accord du propriétaire. Une
    mission faite de textes déjà validés, à leur version validée, s'ouvre sans nouvel accord :
    on valide un message une fois, pas à chaque publication."""
    debut, fin = campagne.debut_le, campagne.fin_le
    dernier = donnees.fin or donnees.jour
    if donnees.fin is not None and donnees.fin < donnees.jour:
        raise _invalide("Une mission de longue durée finit après son premier jour.")
    if debut and fin and not (debut <= donnees.jour and dernier <= fin):
        raise _invalide("Les jours de la mission sont hors des dates de la campagne.")
    if donnees.mode_choix == ModeChoix.UNIQUE and donnees.max_choix != 1:
        raise _invalide("Un choix unique laisse une seule offre par bénévole.")
    if donnees.max_choix > len(donnees.offres):
        raise _invalide("Le nombre de choix dépasse le nombre d'offres.")
    ouvre = _utc(donnees.ouvre_le) if donnees.ouvre_le else None
    ferme = _utc(donnees.ferme_le) if donnees.ferme_le else None
    if ouvre and ferme and ferme <= ouvre:
        raise _invalide("L'heure de fermeture suit l'heure d'ouverture.")
    if ouvre and ouvre.date() > dernier:
        raise _invalide("Le plan ouvre au plus tard le jour de ses publications.")
    if ferme and ferme.date() < donnees.jour:
        raise _invalide("Le plan ferme au plus tôt le jour de ses publications.")
    # Sans heure choisie, la mission ne prend plus de choix à 22 h son dernier jour.
    fermeture = ferme or datetime.combine(dernier, vues.HEURE_FERMETURE, tzinfo=UTC)
    if ouvre and ferme is None and ouvre >= fermeture:
        raise _invalide(
            f"Sans heure de fermeture, la mission ne prend plus de choix à {HEURE_FERMETURE} : "
            "faites-la ouvrir avant, ou donnez-lui une heure de fermeture."
        )
    devient_publiee = donnees.statut == StatutPlan.PUBLIE and (
        plan is None or plan.statut != StatutPlan.PUBLIE
    )
    if devient_publiee and _se_fermerait_aussitot(dernier, ferme):
        raise _invalide(
            f"{TROP_TARD} Programmez-la pour demain, ou donnez-lui une heure de fermeture."
        )
    rapports = _utc(donnees.rapports_jusquau) if donnees.rapports_jusquau else None
    if rapports and rapports.date() < donnees.jour:
        raise _invalide("Les rapports se ferment au plus tôt le jour de la mission.")
    couples = [(o.reseau, o.format) for o in donnees.offres]
    if any(not mesures_admises(reseau, format_) for reseau, format_ in couples):
        raise _invalide("Réseau ou format non reconnu.")
    if len(set(couples)) != len(couples):
        raise _invalide("Une seule offre par réseau et par format dans un plan.")
    contenus = {
        c.id: c
        for c in await session.scalars(
            select(Contenu).where(
                Contenu.campagne_id == campagne.id,
                Contenu.id.in_({o.contenu_id for o in donnees.offres}),
            )
        )
    }
    if any(contenus.get(o.contenu_id) is None for o in donnees.offres):
        raise _invalide("Une offre cite un contenu qui n'est pas dans cette campagne.")
    deja_valides = all(
        vues.contenu_approuve(contenus[o.contenu_id], campagne)
        and contenus[o.contenu_id].version == o.contenu_version
        for o in donnees.offres
    )
    if (
        not sans_accord
        and not deja_valides
        and donnees.statut == StatutPlan.PUBLIE
        and (plan is None or plan.statut != StatutPlan.PUBLIE)
    ):
        donnees.statut = StatutPlan.A_VALIDER
    for entree in donnees.offres:
        contenu = contenus[entree.contenu_id]
        try:
            entree.lien_ressource = liens.lien_public(entree.lien_ressource)
        except liens.LienInvalide as exc:
            raise _invalide(str(exc)) from exc
        valide = vues.contenu_approuve(contenu, campagne)
        # Une mission « à valider » attend l'accord, qui validera aussi son texte.
        if donnees.statut == StatutPlan.PUBLIE and not (
            valide and contenu.version == entree.contenu_version
        ):
            raise _invalide(
                f"« {entree.titre} » : le texte de publication doit être validé pour cette "
                "version avant diffusion."
            )
    choisies: dict[UUID, int] = {}
    if plan is None:
        plan = PlanDigital(campagne_id=campagne.id, revision=0, offres=[])
        session.add(plan)
    else:
        acces.verifier_revision(plan, donnees.revision_attendue)
        lignes = await session.execute(
            select(Affectation.offre_id, func.count())
            .where(Affectation.plan_id == plan.id)
            .group_by(Affectation.offre_id)
        )
        choisies = {offre_id: nombre for offre_id, nombre in lignes if offre_id}
        if choisies and donnees.jour != plan.jour:
            raise _conflit("Des bénévoles ont déjà choisi : le jour du plan ne change plus.")
        if choisies and donnees.statut in (StatutPlan.BROUILLON, StatutPlan.A_VALIDER):
            raise _conflit("Des bénévoles ont déjà choisi : fermez le plan plutôt.")
        if choisies and donnees.fin is not None and donnees.fin < horloge.aujourd_hui():
            raise _conflit("Des bénévoles ont déjà choisi : la mission ne finit pas dans le passé.")
    plan.jour, plan.fin, plan.mode_choix = donnees.jour, donnees.fin, donnees.mode_choix
    plan.max_choix, plan.statut = donnees.max_choix, donnees.statut
    plan.ouvre_le, plan.ferme_le = ouvre, ferme
    plan.rapports_jusquau = rapports
    plan.revision += 1

    anciennes = {o.id: o for o in plan.offres}
    gardees: list[OffreDigitale] = []
    for position, entree in enumerate(donnees.offres):
        offre = anciennes.get(entree.id) if entree.id else None
        if offre is None:
            offre = OffreDigitale()
        elif offre.id in choisies and (offre.reseau, offre.format) != (
            entree.reseau,
            entree.format,
        ):
            raise _conflit("Une offre déjà choisie garde son réseau et son format.")
        offre.position, offre.titre = position, entree.titre
        offre.reseau, offre.format = entree.reseau, entree.format
        offre.consignes, offre.lien_ressource = entree.consignes, entree.lien_ressource
        offre.contenu_id, offre.contenu_version = entree.contenu_id, entree.contenu_version
        offre.contenu = contenus[entree.contenu_id]
        gardees.append(offre)
    if any(o.id in choisies for o in anciennes.values() if o not in gardees):
        raise _conflit("Une offre déjà choisie par un bénévole ne se retire pas.")
    plan.offres = gardees  # les offres retirées sont supprimées (delete-orphan)
    await session.flush()
    return plan


async def enregistrer_objectifs(
    session: AsyncSession, campagne: Campagne, donnees: ObjectifsEntree
) -> list[ObjectifDigital]:
    cles = [(o.reseau, o.format, o.mesure) for o in donnees.objectifs]
    if len(set(cles)) != len(cles):
        raise _invalide("Un seul objectif par réseau, format et compteur.")
    for reseau, format_, mesure in cles:
        if mesure not in mesures_admises(reseau, format_):
            raise _invalide("Ce compteur n'existe pas pour ce réseau et ce format.")
    for ancien in await session.scalars(
        select(ObjectifDigital).where(ObjectifDigital.campagne_id == campagne.id)
    ):
        await session.delete(ancien)
    await session.flush()
    objectifs = [
        ObjectifDigital(campagne_id=campagne.id, **o.model_dump()) for o in donnees.objectifs
    ]
    session.add_all(objectifs)
    await session.flush()
    return objectifs


# --- Publier une mission en quelques gestes -----------------------------------------------------


def _approuver(contenu: Contenu, ctx: Contexte, reference: str) -> None:
    """La publication par quelqu'un qui publie seul vaut validation de cette version du texte."""
    if contenu.version_approuvee == contenu.version and contenu.valide_direction:
        return
    contenu.valide_direction = True
    contenu.version_approuvee = contenu.version
    contenu.approuve_le, contenu.approuve_par = horloge.maintenant(), ctx.compte_id
    contenu.reference = contenu.reference or reference
    if contenu.statut not in (StatutContenu.PRET, StatutContenu.PUBLIE):
        contenu.statut = StatutContenu.PRET
    contenu.revision += 1


async def _joindre(
    session: AsyncSession,
    ctx: Contexte,
    campagne: Campagne,
    contenu: Contenu,
    ids: list[UUID],
    *,
    nouveau: bool,
) -> list[Fichier]:
    """Les fichiers déposés juste avant la publication rejoignent le texte, et sont remis aux
    bénévoles avec lui. Sur un texte déjà validé, c'est une nouvelle version, à valider."""
    lignes = list(
        await session.scalars(
            select(Fichier)
            .where(Fichier.id.in_(ids), Fichier.campagne_id == campagne.id)
            .with_for_update()
        )
    )
    if len(lignes) != len(set(ids)) or any(
        f.contenu_id is not None
        or f.miniature_de is not None
        # Un partenaire joint seulement ce qu'il a lui-même déposé.
        or (ctx.role == Role.PARTENAIRE and f.depose_par != ctx.compte_id)
        for f in lignes
    ):
        raise _invalide("Un fichier joint n'est pas un support libre de cette campagne.")
    for f in lignes:
        f.contenu_id, f.pour_benevoles = contenu.id, True
        f.revision += 1
    if not nouveau:
        contenu.version += 1
        contenu.valide_direction = contenu.valide_medical = False
        contenu.version_approuvee = contenu.approuve_le = contenu.approuve_par = None
        contenu.revision += 1
    return lignes


# Un bénévole prend sept réseaux et formats au plus dans une même mission.
MAX_CHOIX = 7


def _garder_les_publications(
    contenu: Contenu, donnees: PublicationEntree, joints: list[Fichier]
) -> None:
    """Les publications lues dans le dossier (D53) : chacune garde ses fichiers, retrouvés par
    leur nom parmi ceux du kit (une couverture, devenue la miniature de sa vidéo, n'y est plus),
    pour un réseau et un format de la mission."""
    choisies = {f"{r.reseau}:{r.format}" for r in donnees.reseaux}
    hors = sorted({p.cible for p in donnees.publications} - choisies)
    if hors:
        raise _invalide(
            f"Une publication du dossier vise un format absent de la mission : {hors[0]}."
        )
    reseaux = {r.reseau for r in donnees.reseaux}

    def souche(nom: str) -> str:
        # Le nom gardé est « propre » (sans chemin, extension en minuscules) : on compare sans
        # l'extension ni la casse.
        return fichiers.nom_propre(nom, "x").rsplit(".", 1)[0].casefold()

    par_nom = {souche(f.nom): str(f.id) for f in joints}
    contenu.publications = [
        {
            "cible": p.cible,
            "titre": p.titre,
            "fichiers": list(
                dict.fromkeys(par_nom[souche(n)] for n in p.fichiers if souche(n) in par_nom)
            ),
            "texte": p.texte,
            "notes": p.notes,
        }
        for p in donnees.publications
    ]
    contenu.consignes_reseaux = {
        r: t for r, t in donnees.consignes_reseaux.items() if r in reseaux and t
    }


async def publier(
    session: AsyncSession, ctx: Contexte, campagne: Campagne, donnees: PublicationEntree
) -> PlanDigital:
    """Le texte, les réseaux, quand : une mission prête pour les bénévoles. Publiée tout de suite
    si l'auteur publie seul, sinon envoyée pour l'accord du propriétaire."""
    seul = await publie_seul(session, ctx, campagne)
    # La chaîne : celle du partenaire qui publie, sinon celle de YASAL.
    chaine = ctx.structure_id if ctx.role == Role.PARTENAIRE else None
    if ctx.role == Role.PARTENAIRE and chaine is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Votre accès n'est rattaché à aucune structure."
        )
    if donnees.contenu_id:
        contenu = await session.get(Contenu, donnees.contenu_id, with_for_update=True)
        if contenu is None or contenu.campagne_id != campagne.id:
            raise _invalide("Ce texte n'appartient pas à cette campagne.")
        if ctx.role == Role.PARTENAIRE and contenu.structure_id != chaine:
            raise _invalide("Un partenaire publie les textes de sa propre chaîne.")
        if contenu.retire_le is not None:
            raise _invalide("Ce texte a été retiré de la Bibliothèque.")
    else:
        if not donnees.texte_publication.strip():
            raise _invalide("Écrivez le texte que les bénévoles publieront.")
        choisis = {r.reseau for r in donnees.reseaux}
        try:
            lien = liens.lien_public(donnees.lien) if donnees.lien else ""
        except liens.LienInvalide as exc:
            raise _invalide(str(exc)) from exc
        contenu = Contenu(
            campagne_id=campagne.id,
            titre=donnees.titre,
            canal=", ".join(dict.fromkeys(nom_reseau(r.reseau) for r in donnees.reseaux))[:100],
            texte_publication=donnees.texte_publication,
            mots_cles=donnees.mots_cles,
            # Seulement pour les réseaux de la mission : une légende sans réseau ne sert à rien.
            legendes={r: t for r, t in donnees.legendes.items() if r in choisis},
            comptes={
                r: c for r, c in donnees.comptes.items() if r == TOUS_LES_RESEAUX or r in choisis
            },
            # Le compte TikTok est gardé même hors de la mission : il part sur les statuts WhatsApp
            # et dans les relais des bénévoles qui n'ont pas les réseaux de la mission.
            liens_comptes={
                r: u for r, u in donnees.liens_comptes.items() if r in choisis or r == "tiktok"
            },
            lien=lien,
            prevu_le=donnees.jour,
            statut=StatutContenu.A_VALIDER,
            version=1,
            revision=1,
            structure_id=chaine,
            depose_par=ctx.compte_id,
        )
        session.add(contenu)
        await session.flush()
    joints = (
        await _joindre(
            session, ctx, campagne, contenu, donnees.fichiers, nouveau=not donnees.contenu_id
        )
        if donnees.fichiers
        else []
    )
    if donnees.publications or donnees.consignes_reseaux:
        if donnees.contenu_id:
            raise _invalide("Les publications d'un dossier accompagnent un nouveau texte.")
        _garder_les_publications(contenu, donnees, joints)
    if campagne.relecture_clinique_requise and not (
        contenu.valide_medical and contenu.version_approuvee == contenu.version
    ):
        if not (donnees.relu_par_professionnel and donnees.relecteur):
            raise _invalide(
                "Cette campagne exige la relecture d'un professionnel : cochez-la et nommez-le."
            )
        contenu.valide_medical, contenu.relecteur = True, donnees.relecteur
    if seul and not donnees.brouillon:
        role = LIBELLES_ROLE[Role(ctx.role)] if ctx.role else ""
        _approuver(contenu, ctx, f"Publiée par {role.lower()} le {horloge.aujourd_hui():%d/%m/%Y}")
    nombre = len(donnees.reseaux)
    entree = PlanEntree(
        jour=donnees.jour,
        fin=None if donnees.fin == donnees.jour else donnees.fin,
        mode_choix=ModeChoix.MULTIPLE if nombre > 1 else ModeChoix.UNIQUE,
        max_choix=min(nombre, MAX_CHOIX),
        statut=StatutPlan.BROUILLON if donnees.brouillon else StatutPlan.PUBLIE,
        ouvre_le=donnees.ouvre_le,
        ferme_le=donnees.ferme_le,
        rapports_jusquau=donnees.rapports_jusquau,
        offres=[
            OffreEntree(
                titre=f"{donnees.titre} · {nom_reseau(r.reseau)}"[:200],
                reseau=r.reseau,
                format=r.format,
                consignes=donnees.consignes,
                contenu_id=contenu.id,
                contenu_version=contenu.version,
            )
            for r in donnees.reseaux
        ],
    )
    plan = await enregistrer_plan(session, campagne, None, entree, sans_accord=seul)
    plan.auteur_id, plan.auteur_role = ctx.compte_id, str(ctx.role or "")
    plan.structure_id = chaine
    if plan.statut == StatutPlan.PUBLIE:
        plan.valide_par, plan.valide_le = ctx.compte_id, horloge.maintenant()
    return plan


async def donner_accord(
    session: AsyncSession, ctx: Contexte, campagne: Campagne, plan: PlanDigital, accepte: bool
) -> None:
    """L'accord du propriétaire sur une mission « à valider » : publiée, avec ses textes validés,
    ou renvoyée en brouillon à son auteur."""
    if plan.statut != StatutPlan.A_VALIDER:
        raise _conflit("Cette mission n'attend pas d'accord.")
    if not accepte:
        plan.statut = StatutPlan.BROUILLON
        plan.revision += 1
        return
    if _se_fermerait_aussitot(vues.dernier_jour(plan), plan.ferme_le):
        raise _conflit(
            f"{TROP_TARD} Renvoyez-la à son auteur, ou donnez-lui une heure de fermeture."
        )
    reference = f"Accord du propriétaire le {horloge.aujourd_hui():%d/%m/%Y}"
    for offre in plan.offres:
        contenu = offre.contenu
        if contenu.version != offre.contenu_version:
            raise _conflit(f"« {offre.titre} » : le texte a changé depuis l'envoi. Rechargez.")
        if campagne.relecture_clinique_requise and not contenu.valide_medical:
            raise _invalide(
                f"« {offre.titre} » : cette campagne exige la relecture d'un professionnel."
            )
        _approuver(contenu, ctx, reference)
    plan.statut = StatutPlan.PUBLIE
    plan.valide_par, plan.valide_le = ctx.compte_id, horloge.maintenant()
    plan.revision += 1


# --- Le choix du bénévole ---------------------------------------------------------------------


async def choisir(
    session: AsyncSession,
    ctx: Contexte,
    parametres: ParametresCampagnes,
    request: Request,
    donnees: ChoixEntree,
) -> list[Affectation]:
    assert ctx.profil_id is not None
    if len(set(donnees.offres)) != len(donnees.offres):
        raise _invalide("Choisissez des offres différentes.")
    # Verrou sur la fiche du bénévole : deux choix simultanés du même bénévole se suivent.
    await session.execute(select(Profil.id).where(Profil.id == ctx.profil_id).with_for_update())
    plan = await session.scalar(
        select(PlanDigital).where(PlanDigital.id == donnees.plan_id).options(AVEC_OFFRES)
    )
    if plan is None or not ctx.couvre(plan.campagne_id) or plan.statut != StatutPlan.PUBLIE:
        raise _conflit(INDISPONIBLE)
    aujourdhui = horloge.aujourd_hui()
    if vues.dernier_jour(plan) < aujourdhui:
        raise _conflit(JOUR_PASSE)
    maintenant = horloge.maintenant()
    if plan.ouvre_le is not None and maintenant < plan.ouvre_le:
        raise _conflit(f"Ces publications ouvrent {_instant_en_clair(plan.ouvre_le)}.")
    ferme = vues.fermeture(plan)
    if maintenant >= ferme:
        raise _conflit(f"Les choix sont fermés depuis {_instant_en_clair(ferme)}.")
    campagne = await acces.campagne_par_id(session, ctx, plan.campagne_id)
    acces.ouverte(campagne)
    acces.active(campagne)
    acces.datee(campagne)
    acces.nominatif_ouvert(campagne, parametres)
    offres = {o.id: o for o in plan.offres}
    for offre_id in donnees.offres:
        offre = offres.get(offre_id)
        if offre is None:
            raise _conflit(INDISPONIBLE)
        if not (
            vues.contenu_approuve(offre.contenu, campagne)
            and offre.contenu.version == offre.contenu_version
        ):
            raise _conflit("Cette offre attend une nouvelle validation de son texte.")
    deja = {
        a.offre_id: a
        for a in await session.scalars(
            select(Affectation).where(
                Affectation.plan_id == plan.id,
                Affectation.profil_id == ctx.profil_id,
                Affectation.genre == Genre.DIGITALE,
            )
        )
    }
    if any(o in deja and deja[o].statut == StatutMission.ANNULEE for o in donnees.offres):
        raise _conflit("Une mission annulée doit être revue par votre référent.")
    total = set(deja) | set(donnees.offres)
    if len(total) > plan.max_choix or (plan.mode_choix == ModeChoix.UNIQUE and len(total) > 1):
        raise _conflit("Le nombre de choix dépasse la limite de ce plan.")
    nouvelles = [o for o in donnees.offres if o not in deja]
    creees: list[Affectation] = []
    if nouvelles:
        await capacite.reserver(
            session,
            "affectations",
            parametres.affectations_max,
            "Le nombre maximal de missions est atteint : prévenez votre référent.",
            len(nouvelles),
        )
        for offre_id in nouvelles:
            mission = Affectation(
                campagne_id=campagne.id,
                profil_id=ctx.profil_id,
                genre=Genre.DIGITALE,
                plan_id=plan.id,
                offre_id=offre_id,
                titre=offres[offre_id].titre,
                # Une mission de longue durée prise en cours de route : le jour de la prise.
                jour=max(plan.jour, aujourdhui),
                statut=StatutMission.ACCEPTEE,
                presence=Presence.A_CONFIRMER,
                reponse=Reponse.ACCEPTEE,
                repondu_le=maintenant,
                cree_par=ctx.compte_id,
            )
            session.add(mission)
            creees.append(mission)
        await session.flush()
        acces.tracer(
            session,
            ctx,
            request,
            "digital.choix",
            "plan",
            plan.id,
            {"campagne": campagne.reference, "missions": [str(m.id) for m in creees]},
        )
    await session.commit()
    return creees


# --- Le relevé du bénévole ----------------------------------------------------------------------


PUBLIE_AVANT = "La publication date du jour de la mission ou d'après, pas d'avant."


def verifier_fenetre(plan: PlanDigital, maintenant: datetime) -> None:
    """Une preuve s'envoie tant que la mission accepte les rapports, pas seulement le jour même."""
    if not vues.rapports_ouverts(plan, maintenant):
        fin = vues.fin_des_rapports(plan)
        raise _conflit(
            f"Les rapports de cette mission sont fermés depuis {_instant_en_clair(fin)}. "
            "Votre référent peut les rouvrir."
        )


async def declarer(
    session: AsyncSession,
    ctx: Contexte,
    parametres: ParametresCampagnes,
    request: Request,
    donnees: ReleveEntree,
) -> ReleveDigital:
    mission = await session.scalar(
        select(Affectation)
        .where(Affectation.id == donnees.affectation_id)
        .options(
            selectinload(Affectation.offre).selectinload(OffreDigitale.plan),
            selectinload(Affectation.releve),
        )
        .with_for_update(of=Affectation)
    )
    if (
        mission is None
        or mission.profil_id != ctx.profil_id
        or mission.genre != Genre.DIGITALE
        or mission.offre is None
        or not ctx.couvre(mission.campagne_id)
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cette mission ne vous est pas confiée.")
    campagne = await acces.campagne_par_id(session, ctx, mission.campagne_id)
    acces.ouverte(campagne)
    acces.nominatif_ouvert(campagne, parametres)
    if mission.statut == StatutMission.ANNULEE:
        raise _conflit("Cette mission est annulée : voyez votre référent.")
    ancien = mission.releve
    if (ancien.revision if ancien else 0) != donnees.revision_attendue:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {
                "code": "conflit",
                "message": (
                    "Un relevé plus récent existe déjà. Rien n'a été enregistré : rechargez, "
                    "puis reprenez votre saisie."
                ),
                "revision": ancien.revision if ancien else 0,
            },
        )
    maintenant = horloge.maintenant()
    verifier_fenetre(mission.offre.plan, maintenant)
    publie, observe = _utc(donnees.publie_le), _utc(donnees.observe_le)
    if mission.jour is None or publie.date() < mission.jour:
        raise _invalide(PUBLIE_AVANT)
    if observe < publie:
        raise _invalide("Les compteurs se relèvent après la publication, pas avant.")
    if observe > maintenant + AVANCE_TOLEREE:
        raise _invalide(
            "L'heure saisie est dans le futur. Vérifiez l'heure de votre téléphone (heure de "
            "Bamako), puis réessayez."
        )
    # Un téléphone un peu en avance : l'instant retenu est celui du serveur, à la minute, pour
    # qu'un relevé suivant (qui reprend l'heure de publication à la minute) reste accepté.
    juste = maintenant.replace(second=0, microsecond=0)
    observe = min(observe, juste)
    publie = min(publie, observe)
    if publie.date() < mission.jour:
        raise _invalide(PUBLIE_AVANT)
    if ancien and (publie != ancien.publie_le or observe < ancien.observe_le):
        raise _invalide(
            "Un nouveau relevé garde la date de publication et une observation plus récente."
        )
    offre = mission.offre
    try:
        lien = liens.lien_public(donnees.lien_publication, offre.reseau)
    except liens.LienInvalide as exc:
        raise _invalide(str(exc)) from exc
    cle = liens.cle_publication(lien)
    if ancien and ancien.cle_publication and cle != ancien.cle_publication:
        raise _invalide("Le lien ne peut pas être remplacé par celui d'une autre publication.")
    admises = mesures_admises(offre.reseau, offre.format)
    if any(mesure not in admises for mesure in donnees.mesures):
        raise _invalide("Un compteur n'existe pas pour ce réseau et ce format.")
    # « J'ai publié » d'un seul geste : le bénévole déclare sa publication sans compteur, et les
    # ajoute plus tard s'il le peut. La publication compte déjà ; les sommes n'en changent pas.
    mesures = {m: v for m, v in donnees.mesures.items() if v is not None}
    if cle:
        doublon = await session.scalar(
            select(ReleveDigital.id).where(
                ReleveDigital.campagne_id == campagne.id,
                ReleveDigital.cle_publication == cle,
                ReleveDigital.affectation_id != mission.id,
            )
        )
        if doublon:
            raise _conflit("Cette publication est déjà déclarée pour une autre mission.")
    releve = ancien
    if releve is None:
        releve = ReleveDigital(
            affectation_id=mission.id, campagne_id=campagne.id, revision=0, soumis_par=ctx.compte_id
        )
        session.add(releve)
    releve.publie_le, releve.observe_le = publie, observe
    releve.lien_publication, releve.cle_publication = lien, cle
    releve.mesures = mesures
    releve.compte_rendu = donnees.compte_rendu
    releve.statut, releve.motif_revue = StatutReleve.SOUMIS, MotifRevue.A_VERIFIER
    releve.soumis_par, releve.soumis_le = ctx.compte_id, maintenant
    releve.relu_par = releve.relu_le = None  # « approuve » garde la dernière version relue
    releve.revision += 1
    try:
        await session.flush()
    except IntegrityError as exc:
        # Le même lien déclaré par deux bénévoles au même instant : la base n'en garde qu'un,
        # et le second reçoit le même message que s'il était arrivé après.
        await session.rollback()
        raise _conflit("Cette publication est déjà déclarée pour une autre mission.") from exc
    acces.tracer(
        session,
        ctx,
        request,
        "digital.releve",
        "releve",
        releve.id,
        {"campagne": campagne.reference, "revision": releve.revision},
    )
    await session.commit()
    return releve


# --- La relecture de la direction ---------------------------------------------------------------

MOTIFS = {
    "relu": (MotifRevue.DECLARATION_CONFIRMEE,),
    "rejete": (MotifRevue.INCOMPLET, MotifRevue.DOUBLON, MotifRevue.INCOHERENT),
}


async def relire(
    session: AsyncSession,
    ctx: Contexte,
    parametres: ParametresCampagnes,
    request: Request,
    releve_id: UUID,
    donnees: RevueEntree,
) -> ReleveDigital:
    releve = await session.get(ReleveDigital, releve_id, with_for_update=True)
    if releve is None or not ctx.couvre(releve.campagne_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Relevé inconnu")
    campagne = await acces.campagne_par_id(session, ctx, releve.campagne_id)
    acces.ouverte(campagne)
    acces.nominatif_ouvert(campagne, parametres)
    acces.verifier_revision(releve, donnees.revision_attendue)
    if releve.statut != StatutReleve.SOUMIS:
        raise _conflit("Ce relevé a déjà été relu : attendez une nouvelle déclaration.")
    if donnees.motif not in MOTIFS[donnees.decision]:
        raise _invalide("Ce motif ne correspond pas à la décision.")
    maintenant = horloge.maintenant()
    releve.statut = StatutReleve.RELU if donnees.decision == "relu" else StatutReleve.REJETE
    releve.motif_revue = donnees.motif
    releve.relu_par, releve.relu_le = ctx.compte_id, maintenant
    releve.revision += 1
    if donnees.decision == "relu":
        releve.approuve = {
            "mesures": dict(releve.mesures),
            "publie_le": releve.publie_le.isoformat(),
            "observe_le": releve.observe_le.isoformat(),
            "relu_le": maintenant.isoformat(),
            "revision": releve.revision,
        }
    # Non retenu : c'est cette déclaration qui est écartée. Ce qui avait été relu avant elle, pour
    # la même publication, reste compté (« approuve » n'est pas effacé).
    acces.tracer(
        session,
        ctx,
        request,
        f"digital.{releve.statut}",
        "releve",
        releve.id,
        {"campagne": campagne.reference, "motif": releve.motif_revue},
    )
    await session.commit()
    return releve


# --- La synthèse --------------------------------------------------------------------------------

_SOMMES = """
SELECT o.reseau, o.format, m.key AS mesure,
       COALESCE(SUM(CASE WHEN jsonb_typeof(m.value) = 'number'
                         THEN (m.value #>> '{{}}')::bigint END), 0) AS somme,
       COUNT(*) FILTER (WHERE jsonb_typeof(m.value) = 'string') AS petits,
       COUNT(*) AS connus
FROM releves_digitaux r
JOIN affectations a ON a.id = r.affectation_id AND a.statut <> 'annulee'
JOIN offres_digitales o ON o.id = a.offre_id
CROSS JOIN LATERAL jsonb_each({source}) AS m(key, value)
WHERE r.campagne_id = :campagne AND {filtre}
GROUP BY o.reseau, o.format, m.key
"""
# Déclaré : la déclaration en cours ; si elle n'a pas été retenue, la dernière version relue de la
# même publication, sinon rien. Un doublon écarté ne gonfle donc pas le « déclaré ».
_COMPTE = "(r.statut <> 'rejete' OR r.approuve IS NOT NULL)"
_DECLARE = text(
    _SOMMES.format(
        source="CASE WHEN r.statut = 'rejete' THEN r.approuve -> 'mesures' ELSE r.mesures END",
        filtre=_COMPTE,
    )
)
_RELU = text(_SOMMES.format(source="r.approuve -> 'mesures'", filtre="r.approuve IS NOT NULL"))
_PARTS = text(
    f"""
SELECT o.reseau, o.format, COUNT(*) FILTER (WHERE {_COMPTE}) AS releves,
       COUNT(*) FILTER (WHERE r.approuve IS NOT NULL) AS relus
FROM releves_digitaux r
JOIN affectations a ON a.id = r.affectation_id AND a.statut <> 'annulee'
JOIN offres_digitales o ON o.id = a.offre_id
WHERE r.campagne_id = :campagne
GROUP BY o.reseau, o.format
"""
)


_ETATS = text(
    f"""
SELECT COUNT(*) FILTER (WHERE {_COMPTE}),
       COUNT(*) FILTER (WHERE r.statut = 'soumis'),
       COUNT(*) FILTER (WHERE r.approuve IS NOT NULL),
       COUNT(*) FILTER (WHERE r.statut = 'rejete')
FROM releves_digitaux r
JOIN affectations a ON a.id = r.affectation_id AND a.statut <> 'annulee'
WHERE r.campagne_id = :campagne
"""
)


async def synthese(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    """Par réseau, format et compteur : ce qui est déclaré, ce qui est relu, la cible. Les sommes
    se font dans la base ; un total n'est exact que si aucune part n'est « moins de 5 »."""
    parametres = {"campagne": campagne.id}
    parts = {
        (reseau, format_): (releves, relus)
        for reseau, format_, releves, relus in await session.execute(_PARTS, parametres)
    }
    cumuls: dict[str, dict[tuple[str, str, str], Cumul]] = {"declare": {}, "relu": {}}
    for nom, requete, indice in (("declare", _DECLARE, 0), ("relu", _RELU, 1)):
        for reseau, format_, mesure, somme, petits, connus in await session.execute(
            requete, parametres
        ):
            cumuls[nom][(reseau, format_, mesure)] = Cumul(
                int(somme), int(petits), int(connus), parts.get((reseau, format_), (0, 0))[indice]
            )
    objectifs = {
        (o.reseau, o.format, o.mesure): o
        for o in await session.scalars(
            select(ObjectifDigital).where(ObjectifDigital.campagne_id == campagne.id)
        )
    }
    couples = sorted(set(parts) | {(r, f) for r, f, _ in objectifs})
    lignes = []
    for reseau, format_ in couples:
        releves, relus = parts.get((reseau, format_), (0, 0))
        for mesure in mesures_admises(reseau, format_):
            cle = (reseau, format_, mesure)
            objectif = objectifs.get(cle)
            lignes.append(
                {
                    "reseau": reseau,
                    "nom_reseau": nom_reseau(reseau),
                    "format": format_,
                    "nom_format": FORMATS.get(format_, format_),
                    "mesure": mesure,
                    "libelle": MESURES[mesure],
                    "declare": cumuls["declare"].get(cle, Cumul(attendus=releves)).vue(),
                    "relu": cumuls["relu"].get(cle, Cumul(attendus=relus)).vue(),
                    "cible": objectif.cible if objectif else None,
                    "source_cible": objectif.source if objectif else None,
                }
            )
    missions: dict[str, int] = defaultdict(int)
    for statut, nombre in await session.execute(
        select(Affectation.statut, func.count())
        .where(Affectation.campagne_id == campagne.id, Affectation.genre == Genre.DIGITALE)
        .group_by(Affectation.statut)
    ):
        missions[statut] = nombre
    # Les mêmes relevés que dans les sommes : ceux des missions non annulées. « Relus » : ceux
    # qui ont une version relue, même si une déclaration plus récente attend ou n'est pas retenue.
    declarees, a_relire, relues, non_retenues = (await session.execute(_ETATS, parametres)).one()
    return {
        "missions": {
            "choisies": sum(n for s, n in missions.items() if s != StatutMission.ANNULEE),
            "annulees": missions[StatutMission.ANNULEE],
            "declarees": declarees,
            "a_relire": a_relire,
            "relues": relues,
            "non_retenues": non_retenues,
        },
        "lignes": lignes,
        "petit_nombre": PETIT,
        "avertissement": (
            "Déclarations de bénévoles, sans connexion aux réseaux. Les vues ne sont pas des "
            "personnes ; les totaux de réseaux différents ne s'additionnent pas."
        ),
    }
