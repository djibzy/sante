"""L'annuaire de coordination et les missions de terrain.

Une fiche de bénévole a huit champs. Un seul compte, nommé par le propriétaire, modifie
l'annuaire. Une mission n'a aucun texte libre. Les listes sont paginées : jamais tout l'annuaire
dans une réponse.
"""

from datetime import date
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, capacite, vues
from campagnes.acces import Contexte
from campagnes.models import Activite, Affectation, Campagne, Membre, Profil
from campagnes.referentiel import (
    Disponibilite,
    Genre,
    Presence,
    Reponse,
    StatutDemande,
    StatutMembre,
    StatutMission,
)
from campagnes.routes import COORDINATEUR, conflit, introuvable, invalide, parametres
from campagnes.schemas import AffectationEntree, AnnulationEntree, ProfilEntree
from socle.db import session_db
from socle.telephones import NumeroInvalide, normaliser_telephone

routeur = APIRouter(prefix="/api/v1", tags=["coordination"])
Limite = Annotated[int, Query(ge=1, le=50)]
Recherche = Annotated[str, Query(max_length=80)]
ACCEPTEES = (StatutMission.ACCEPTEE, StatutMission.BRIEFEE, StatutMission.REALISEE)
# Changer l'un de ces champs change ce que le bénévole avait accepté : sa réponse repart de zéro.
ENGAGEMENT = ("profil_id", "activite_id", "jour", "heure_debut", "heure_fin")


def _motif(texte: str) -> str:
    """Pour ILIKE : les caractères jokers de la saisie sont pris au pied de la lettre."""
    echappe = texte.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{echappe}%"


# --- Annuaire ---------------------------------------------------------------------------------


def _remplir_profil(profil: Profil, donnees: ProfilEntree) -> None:
    disponibilites = [d.value for d in donnees.disponibilites]
    if len(set(disponibilites)) != len(disponibilites) or (
        Disponibilite.INDISPONIBLE in disponibilites and len(disponibilites) > 1
    ):
        raise invalide("Choisissez des disponibilités cohérentes dans la liste proposée.")
    telephone = ""
    if donnees.telephone:
        try:
            telephone = normaliser_telephone(donnees.telephone)
        except NumeroInvalide as exc:
            raise invalide("Téléphone de coordination invalide.") from exc
    profil.prenom, profil.nom, profil.telephone = donnees.prenom, donnees.nom, telephone
    profil.zone, profil.equipe, profil.role = donnees.zone, donnees.equipe, donnees.role
    profil.disponibilites = disponibilites
    profil.statut_demande = donnees.statut_demande


def _visibles(ctx: Contexte) -> Any:
    """Sans accès à toutes les campagnes : les fiches que j'ai créées, et celles qui ont une
    mission dans mes campagnes."""
    if ctx.toutes_campagnes:
        return None
    return or_(
        Profil.cree_par == ctx.compte_id,
        Profil.id.in_(
            select(Affectation.profil_id).where(Affectation.campagne_id.in_(ctx.campagnes))
        ),
    )


@routeur.get("/profils", summary="L'annuaire de coordination, page par page")
async def lister_les_profils(
    request: Request,
    q: Recherche = "",
    statut: StatutDemande | None = None,
    apres: UUID | None = None,
    limite: Limite = 25,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    requete = select(Profil).order_by(Profil.id).limit(limite + 1)
    perimetre = _visibles(ctx)
    if perimetre is not None:
        requete = requete.where(perimetre)
    if q.strip():
        motif = _motif(q.strip())
        requete = requete.where(
            or_(
                (Profil.prenom + " " + Profil.nom).ilike(motif, escape="\\"),
                Profil.zone.ilike(motif, escape="\\"),
                Profil.equipe.ilike(motif, escape="\\"),
            )
        )
    if statut:
        requete = requete.where(Profil.statut_demande == statut)
    if apres:
        requete = requete.where(Profil.id > apres)
    profils = list(await session.scalars(requete))
    page = profils[:limite]
    return {
        "profils": [vues.profil(p) for p in page],
        "suivant": page[-1].id if len(profils) > limite else None,
        "total": await capacite.valeur(session, "profils") if ctx.toutes_campagnes else None,
        "plafond": parametres(request).profils_max,
        "editeur": await acces.editeur_annuaire(session) == ctx.compte_id,
    }


@routeur.post("/profils", status_code=status.HTTP_201_CREATED, summary="Ajouter un bénévole")
async def creer_un_profil(
    donnees: ProfilEntree,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    await acces.exiger_editeur(session, ctx)
    profil = Profil(cree_par=ctx.compte_id)
    _remplir_profil(profil, donnees)
    await capacite.reserver(
        session,
        "profils",
        parametres(request).profils_max,
        "L'annuaire a atteint son nombre maximal de fiches.",
    )
    session.add(profil)
    await session.flush()
    acces.tracer(session, ctx, request, "profil.cree", "profil", profil.id)
    await session.commit()
    return vues.profil(profil)


async def _profil(session: AsyncSession, ctx: Contexte, profil_id: UUID, verrou: bool) -> Profil:
    requete = select(Profil).where(Profil.id == profil_id)
    perimetre = _visibles(ctx)
    if perimetre is not None:
        requete = requete.where(perimetre)
    profil = await session.scalar(requete.with_for_update() if verrou else requete)
    if profil is None:
        raise introuvable("Fiche inconnue")
    return profil


@routeur.get("/profils/{profil_id}", summary="Une fiche de l'annuaire")
async def lire_un_profil(
    profil_id: UUID,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    return vues.profil(await _profil(session, ctx, profil_id, verrou=False))


@routeur.patch("/profils/{profil_id}", summary="Corriger une fiche")
async def modifier_un_profil(
    profil_id: UUID,
    donnees: ProfilEntree,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    await acces.exiger_editeur(session, ctx)
    profil = await _profil(session, ctx, profil_id, verrou=True)
    acces.verifier_revision(profil, donnees.revision_attendue)
    avant = profil.statut_demande
    _remplir_profil(profil, donnees)
    profil.revision += 1
    acces.tracer(
        session,
        ctx,
        request,
        "profil.modifie",
        "profil",
        profil.id,
        {"statut": profil.statut_demande} if avant != profil.statut_demande else None,
    )
    await session.commit()
    return vues.profil(profil)


@routeur.delete(
    "/profils/{profil_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Effacer une fiche, à la demande de la personne",
)
async def effacer_un_profil(
    profil_id: UUID,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> None:
    """Une fiche sans mission ni accès actif s'efface tout de suite. Les autres s'effacent avec
    leur campagne, à la fin de sa conservation (campagnes.conservation)."""
    await acces.exiger_editeur(session, ctx)
    profil = await _profil(session, ctx, profil_id, verrou=True)
    if await session.scalar(
        select(Affectation.id).where(Affectation.profil_id == profil.id).limit(1)
    ):
        raise conflit(
            "Cette fiche porte des missions : elles s'effacent avec leur campagne, à la fin de "
            "sa conservation. D'ici là, passez la fiche en « Refusée » et retirez son accès."
        )
    if await session.scalar(
        select(Membre.id)
        .where(Membre.profil_id == profil.id, Membre.statut == StatutMembre.ACTIF)
        .limit(1)
    ):
        raise conflit("Cette fiche est liée à un accès actif : retirez-le d'abord, dans « Accès ».")
    # Un accès déjà retiré ne retient pas la fiche : il en est détaché.
    await session.execute(
        update(Membre).where(Membre.profil_id == profil.id).values(profil_id=None)
    )
    await session.delete(profil)
    await capacite.liberer(session, "profils")
    acces.tracer(session, ctx, request, "profil.efface", "profil", profil.id)
    await session.commit()


# --- Missions de terrain -----------------------------------------------------------------------


def _controler_mission(donnees: AffectationEntree) -> None:
    if (donnees.heure_debut is None) != (donnees.heure_fin is None):
        raise invalide("Renseignez deux heures cohérentes dans la même journée.")
    debut, fin = donnees.heure_debut, donnees.heure_fin
    if debut and fin and (not donnees.jour or fin <= debut):
        raise invalide("Renseignez deux heures cohérentes dans la même journée.")
    if donnees.statut in ACCEPTEES and not donnees.jour:
        raise invalide("Une mission acceptée a une date.")
    realisee = donnees.statut == StatutMission.REALISEE
    absent = donnees.presence == Presence.ABSENT
    if (realisee and donnees.presence != Presence.PRESENT) or (absent and donnees.heures):
        raise invalide("Les déclarations de présence et de durée ne concordent pas.")


async def _remplir_mission(
    session: AsyncSession, mission: Affectation, campagne: Campagne, donnees: AffectationEntree
) -> None:
    _controler_mission(donnees)
    profil = await session.get(Profil, donnees.profil_id)
    if profil is None or profil.statut_demande != StatutDemande.APPROUVEE:
        raise invalide("La fiche du bénévole doit exister et être approuvée.")
    activite = await session.get(Activite, donnees.activite_id)
    if activite is None or activite.campagne_id != campagne.id:
        raise invalide("Une mission de terrain reste liée à une activité de la campagne.")
    if mission.revision and any(getattr(mission, c) != getattr(donnees, c) for c in ENGAGEMENT):
        mission.reponse, mission.repondu_le = Reponse.AUCUNE, None
    for champ in (*ENGAGEMENT, "titre", "referent", "statut", "presence"):
        setattr(mission, champ, getattr(donnees, champ))
    mission.heures = None if donnees.heures is None else Decimal(str(round(donnees.heures, 1)))


@routeur.get("/campagnes/{reference}/affectations", summary="Missions de la campagne, par page")
async def lister_les_missions(
    reference: str,
    q: Recherche = "",
    jour: str = Query("", pattern=r"^(\d{4}-\d{2}-\d{2})?$"),
    statut: StatutMission | None = None,
    genre: Genre | None = None,
    apres: UUID | None = None,
    limite: Limite = 25,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    requete = (
        select(Affectation, Profil)
        .join(Profil, Profil.id == Affectation.profil_id)
        .where(Affectation.campagne_id == campagne.id)
        .order_by(Affectation.id)
        .limit(limite + 1)
    )
    if q.strip():
        motif = _motif(q.strip())
        requete = requete.where(
            or_(
                (Profil.prenom + " " + Profil.nom).ilike(motif, escape="\\"),
                Affectation.titre.ilike(motif, escape="\\"),
            )
        )
    if jour:
        requete = requete.where(Affectation.jour == date.fromisoformat(jour))
    if statut:
        requete = requete.where(Affectation.statut == statut)
    if genre:
        requete = requete.where(Affectation.genre == genre)
    if apres:
        requete = requete.where(Affectation.id > apres)
    lignes = (await session.execute(requete)).all()
    page = lignes[:limite]
    return {
        "affectations": [vues.affectation(a, p) for a, p in page],
        "suivant": page[-1][0].id if len(lignes) > limite else None,
    }


@routeur.post(
    "/campagnes/{reference}/affectations",
    status_code=status.HTTP_201_CREATED,
    summary="Confier une mission de terrain à un bénévole",
)
async def creer_une_mission(
    reference: str,
    donnees: AffectationEntree,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    campagne = await acces.campagne(session, ctx, reference)
    acces.ouverte(campagne)
    acces.nominatif_ouvert(campagne, parametres(request))
    mission = Affectation(
        campagne_id=campagne.id, genre=Genre.PHYSIQUE, cree_par=ctx.compte_id, revision=0
    )
    await _remplir_mission(session, mission, campagne, donnees)
    mission.revision = 1
    await capacite.reserver(
        session,
        "affectations",
        parametres(request).affectations_max,
        "Le nombre maximal de missions est atteint.",
    )
    session.add(mission)
    await session.flush()
    acces.tracer(
        session, ctx, request, "affectation.creee", "affectation", mission.id,
        {"campagne": campagne.reference},
    )  # fmt: skip
    await session.commit()
    return vues.affectation(mission)


async def _mission(
    session: AsyncSession, ctx: Contexte, mission_id: UUID
) -> tuple[Affectation, Campagne]:
    mission = await session.get(Affectation, mission_id, with_for_update=True)
    if mission is None or not ctx.couvre(mission.campagne_id):
        raise introuvable("Mission inconnue")
    return mission, await acces.campagne_par_id(session, ctx, mission.campagne_id)


@routeur.patch("/affectations/{mission_id}", summary="Corriger une mission de terrain")
async def modifier_une_mission(
    mission_id: UUID,
    donnees: AffectationEntree,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    mission, campagne = await _mission(session, ctx, mission_id)
    acces.verifier_revision(mission, donnees.revision_attendue)
    acces.ouverte(campagne)
    acces.nominatif_ouvert(campagne, parametres(request))
    if mission.genre != Genre.PHYSIQUE:
        raise conflit("Les missions digitales suivent leur circuit : choix, relevé, relecture.")
    await _remplir_mission(session, mission, campagne, donnees)
    mission.revision += 1
    acces.tracer(
        session, ctx, request, "affectation.modifiee", "affectation", mission.id,
        {"campagne": campagne.reference, "statut": mission.statut},
    )  # fmt: skip
    await session.commit()
    return vues.affectation(mission)


@routeur.post("/affectations/{mission_id}/annulation", summary="Annuler une mission")
async def annuler_une_mission(
    mission_id: UUID,
    donnees: AnnulationEntree,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    mission, campagne = await _mission(session, ctx, mission_id)
    acces.verifier_revision(mission, donnees.revision_attendue)
    acces.ouverte(campagne)
    acces.nominatif_ouvert(campagne, parametres(request))
    if mission.statut == StatutMission.REALISEE:
        raise conflit("Une mission réalisée ne s'annule pas.")
    mission.statut = StatutMission.ANNULEE
    mission.revision += 1
    acces.tracer(
        session, ctx, request, "affectation.annulee", "affectation", mission.id,
        {"campagne": campagne.reference, "genre": mission.genre},
    )  # fmt: skip
    await session.commit()
    return vues.affectation(mission)
