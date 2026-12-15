"""L'annuaire de coordination et les missions de terrain.

Une fiche de bénévole a huit champs. Un seul compte, nommé par le propriétaire, modifie
l'annuaire. Une mission n'a aucun texte libre. Les listes sont paginées : jamais tout l'annuaire
dans une réponse.
"""

from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, annuaire, capacite, documents, horloge, vues
from campagnes.acces import Contexte
from campagnes.models import Activite, Affectation, Campagne, Membre, Profil, membres_campagnes
from campagnes.referentiel import (
    DOUBLE_CASQUETTE,
    LIBELLES_NATURE,
    Genre,
    NatureActivite,
    Presence,
    Reponse,
    Role,
    StatutActivite,
    StatutDemande,
    StatutMembre,
    StatutMission,
)
from campagnes.routes import (
    COORDINATEUR,
    Limite,
    Recherche,
    conflit,
    contient,
    introuvable,
    invalide,
    parametres,
)
from campagnes.schemas import (
    AffectationEntree,
    AnnulationEntree,
    ImportProfils,
    MissionsEquipe,
    PresencesEntree,
    ProfilEntree,
)
from socle.db import session_db
from socle.telephones import afficher_telephone

routeur = APIRouter(prefix="/api/v1", tags=["coordination"])
ACCEPTEES = (StatutMission.ACCEPTEE, StatutMission.BRIEFEE, StatutMission.REALISEE)
# Changer l'un de ces champs change ce que le bénévole avait accepté : sa réponse repart de zéro.
ENGAGEMENT = ("profil_id", "activite_id", "jour", "heure_debut", "heure_fin")
# Une mission confiée d'un coup à une équipe : au plus ce nombre de bénévoles par envoi.
LOT = 200


# --- Annuaire ---------------------------------------------------------------------------------


def _habilites(campagnes: Any) -> Any:
    """Les fiches des bénévoles dont l'accès, actif, nomme l'une de ces campagnes, et celles des
    membres de l'équipe qui y agissent aussi comme bénévoles (double casquette)."""
    sur_ces_campagnes = select(membres_campagnes.c.membre_id).where(
        membres_campagnes.c.campagne_id.in_(campagnes)
    )
    return select(Membre.profil_id).where(
        Membre.profil_id.is_not(None),
        Membre.role.in_([Role.BENEVOLE, *DOUBLE_CASQUETTE]),
        Membre.statut == StatutMembre.ACTIF,
        or_(Membre.toutes_campagnes, Membre.id.in_(sur_ces_campagnes)),
    )


def _visibles(ctx: Contexte) -> Any:
    """Sans accès à toutes les campagnes : les fiches que j'ai créées, celles qui ont une
    mission dans mes campagnes, et celles des bénévoles habilités sur mes campagnes."""
    if ctx.toutes_campagnes:
        return None
    return or_(
        Profil.cree_par == ctx.compte_id,
        Profil.id.in_(
            select(Affectation.profil_id).where(Affectation.campagne_id.in_(ctx.campagnes))
        ),
        Profil.id.in_(_habilites(ctx.campagnes)),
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
    # Une fiche vidée à la demande de la personne ne reparaît pas dans l'annuaire.
    requete = select(Profil).where(Profil.efface_le.is_(None)).order_by(Profil.id).limit(limite + 1)
    perimetre = _visibles(ctx)
    if perimetre is not None:
        requete = requete.where(perimetre)
    if q.strip():
        motif = contient(q.strip())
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
    profil = await annuaire.creer(session, ctx, request, parametres(request), donnees)
    await session.commit()
    return vues.profil(profil)


@routeur.post("/profils/import", summary="Importer une liste de bénévoles")
async def importer_des_profils(
    donnees: ImportProfils,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """Jusqu'à 500 lignes par envoi. Les lignes valides entrent ; les autres sont rendues avec
    leur numéro de ligne et la raison. Un numéro déjà présent dans l'annuaire n'est pas recréé."""
    await acces.exiger_editeur(session, ctx)
    bilan = await annuaire.importer(
        session, ctx, request, parametres(request), donnees.lignes, donnees.statut_demande
    )
    await session.commit()
    return bilan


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
    if profil.efface_le:
        raise conflit("Cette fiche a été effacée à la demande de la personne.")
    acces.verifier_revision(profil, donnees.revision_attendue)
    avant = profil.statut_demande
    annuaire.remplir(profil, donnees)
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
    """Sans mission, la fiche disparaît. Avec des missions, elle est vidée : plus de nom, plus
    de numéro, ses missions à venir sont annulées et celles du passé restent sans nom, jusqu'à
    la fin de conservation de leur campagne. Un accès actif se retire d'abord."""
    await acces.exiger_editeur(session, ctx)
    profil = await _profil(session, ctx, profil_id, verrou=True)
    if profil.efface_le:
        raise conflit("Cette fiche est déjà effacée.")
    if await session.scalar(
        select(Membre.id)
        .where(Membre.profil_id == profil.id, Membre.statut == StatutMembre.ACTIF)
        .limit(1)
    ):
        raise conflit("Cette fiche est liée à un accès actif : retirez-le d'abord, dans « Accès ».")
    details = await annuaire.effacer(session, profil)
    acces.tracer(session, ctx, request, "profil.efface", "profil", profil.id, details)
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
    activite: UUID | None = None,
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
        motif = contient(q.strip())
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
    if activite:
        requete = requete.where(Affectation.activite_id == activite)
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
    acces.datee(campagne)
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


# --- En équipe : la même mission pour plusieurs, les présences d'une activité -------------------


async def _activite(
    session: AsyncSession, ctx: Contexte, activite_id: UUID, *, verrou: bool = False
) -> tuple[Activite, Campagne]:
    activite = await session.get(Activite, activite_id, with_for_update=verrou)
    if activite is None or not ctx.couvre(activite.campagne_id):
        raise introuvable("Activité inconnue")
    return activite, await acces.campagne_par_id(session, ctx, activite.campagne_id)


@routeur.post(
    "/campagnes/{reference}/affectations/equipe",
    summary="Confier la même mission à une équipe, une zone ou aux bénévoles de la campagne",
)
async def confier_a_une_equipe(
    reference: str,
    donnees: MissionsEquipe,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """Une mission par bénévole qui n'en a pas encore pour cette activité, aux jour et heures
    de l'activité. Chacun la voit dans son espace et y répond, comme pour une mission confiée
    une à une."""
    campagne = await acces.campagne(session, ctx, reference)
    acces.ouverte(campagne)
    acces.datee(campagne)
    acces.nominatif_ouvert(campagne, parametres(request))
    if not (donnees.equipe or donnees.zone or donnees.habilites):
        raise invalide(
            "Choisissez une équipe, une zone, ou les bénévoles habilités sur cette campagne."
        )
    # L'activité est verrouillée : deux envois au même instant ne créent pas de doublons.
    activite = await session.get(Activite, donnees.activite_id, with_for_update=True)
    if activite is None or activite.campagne_id != campagne.id:
        raise invalide("Une mission de terrain reste liée à une activité de la campagne.")
    if activite.statut == StatutActivite.ANNULEE:
        raise conflit("Cette activité est annulée : aucune mission ne s'y confie.")
    choisis = select(Profil.id).where(
        Profil.statut_demande == StatutDemande.APPROUVEE, Profil.efface_le.is_(None)
    )
    perimetre = _visibles(ctx)
    if perimetre is not None:
        choisis = choisis.where(perimetre)
    if donnees.equipe:
        choisis = choisis.where(func.lower(Profil.equipe) == donnees.equipe.lower())
    if donnees.zone:
        choisis = choisis.where(func.lower(Profil.zone) == donnees.zone.lower())
    if donnees.habilites:
        choisis = choisis.where(Profil.id.in_(_habilites([campagne.id])))
    correspondent = await session.scalar(select(func.count()).select_from(choisis.subquery()))
    deja = select(Affectation.profil_id).where(
        Affectation.activite_id == activite.id, Affectation.statut != StatutMission.ANNULEE
    )
    nouveaux = list(
        await session.scalars(
            choisis.where(Profil.id.not_in(deja)).order_by(Profil.id).limit(LOT + 1)
        )
    )
    if len(nouveaux) > LOT:
        raise conflit(
            f"Plus de {LOT} bénévoles correspondent : précisez l'équipe ou la zone, et envoyez "
            "en plusieurs fois."
        )
    if nouveaux:
        await capacite.reserver(
            session,
            "affectations",
            parametres(request).affectations_max,
            "Le nombre maximal de missions est atteint.",
            len(nouveaux),
        )
        session.add_all(
            Affectation(
                campagne_id=campagne.id,
                profil_id=profil_id,
                genre=Genre.PHYSIQUE,
                activite_id=activite.id,
                titre=donnees.titre,
                jour=activite.jour,
                heure_debut=activite.heure_debut,
                heure_fin=activite.heure_fin,
                referent=donnees.referent,
                cree_par=ctx.compte_id,
            )
            for profil_id in nouveaux
        )
        await session.flush()
        acces.tracer(
            session, ctx, request, "affectation.lot", "activite", activite.id,
            {"campagne": campagne.reference, "missions": len(nouveaux)},
        )  # fmt: skip
    await session.commit()
    return {"creees": len(nouveaux), "deja": (correspondent or 0) - len(nouveaux)}


@routeur.post("/activites/{activite_id}/presences", summary="Noter les présences d'une activité")
async def noter_les_presences(
    activite_id: UUID,
    donnees: PresencesEntree,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """Présent : la mission est réalisée, avec ses heures si elles sont données. Absent : ni
    heures, ni mission réalisée. Une mission modifiée entre-temps n'est pas touchée : elle est
    rendue dans `conflits`, les autres sont enregistrées."""
    activite, campagne = await _activite(session, ctx, activite_id)
    acces.ouverte(campagne)
    acces.nominatif_ouvert(campagne, parametres(request))
    if activite.jour is None or activite.jour > horloge.aujourd_hui():
        raise conflit("Les présences se notent le jour de l'activité, ou après.")
    choisies = [p.id for p in donnees.presences]
    if len(set(choisies)) != len(choisies):
        raise invalide("Une mission figure deux fois dans la liste.")
    missions = {
        m.id: m
        for m in await session.scalars(
            select(Affectation)
            .where(Affectation.id.in_(choisies), Affectation.activite_id == activite.id)
            .with_for_update()
        )
    }
    if len(missions) != len(choisies):
        raise invalide("Une mission de la liste n'appartient pas à cette activité.")
    presents = absents = 0
    conflits: list[UUID] = []
    for notee in donnees.presences:
        mission = missions[notee.id]
        if mission.revision != notee.revision_attendue or mission.statut == StatutMission.ANNULEE:
            conflits.append(mission.id)
            continue
        if notee.presence == Presence.PRESENT:
            mission.presence, mission.statut = Presence.PRESENT, StatutMission.REALISEE
            mission.jour = mission.jour or activite.jour
            if notee.heures is not None:
                mission.heures = Decimal(str(round(notee.heures, 1)))
            presents += 1
        else:
            mission.presence, mission.heures = Presence.ABSENT, None
            if mission.statut == StatutMission.REALISEE:
                mission.statut = StatutMission.ACCEPTEE
            absents += 1
        mission.revision += 1
    if presents or absents:
        acces.tracer(
            session, ctx, request, "affectation.presences", "activite", activite.id,
            {"campagne": campagne.reference, "presents": presents, "absents": absents},
        )  # fmt: skip
    await session.commit()
    return {"enregistrees": presents + absents, "conflits": conflits}


@routeur.get(
    "/activites/{activite_id}/feuille.pdf",
    summary="La feuille de présence d'une activité, à imprimer",
)
async def feuille_de_presence(
    activite_id: UUID,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> Response:
    """Pour le terrain, là où le réseau manque : les bénévoles attendus, leur numéro, une case
    à cocher. Un document nominatif : son édition est journalisée."""
    activite, campagne = await _activite(session, ctx, activite_id)
    acces.nominatif_ouvert(campagne, parametres(request))
    lignes = (
        await session.execute(
            select(Affectation, Profil)
            .join(Profil, Profil.id == Affectation.profil_id)
            .where(
                Affectation.activite_id == activite.id,
                Affectation.statut != StatutMission.ANNULEE,
                Profil.efface_le.is_(None),
            )
            .order_by(func.lower(Profil.nom), func.lower(Profil.prenom), Affectation.id)
            .limit(1000)
        )
    ).all()
    if not lignes:
        raise conflit("Aucune mission n'est confiée pour cette activité.")
    contenu = documents.feuille_pdf(
        documents.Feuille(
            emetteur=parametres(request).nom_service,
            campagne=campagne.nom,
            reference=campagne.reference,
            activite=activite.titre,
            nature=LIBELLES_NATURE[NatureActivite(activite.nature)],
            jour=activite.jour,
            debut=activite.heure_debut,
            fin=activite.heure_fin,
            lieu=activite.lieu,
            responsable=activite.responsable,
            lignes=[
                documents.LigneFeuille(
                    benevole=f"{p.prenom} {p.nom}",
                    telephone=afficher_telephone(p.telephone) if p.telephone else "",
                    equipe=p.equipe,
                    mission=m.titre,
                )
                for m, p in lignes
            ],
            editee_le=horloge.aujourd_hui(),
        )
    )
    acces.tracer(
        session, ctx, request, "feuille.exportee", "activite", activite.id,
        {"campagne": campagne.reference, "benevoles": len(lignes)},
    )  # fmt: skip
    await session.commit()
    return Response(
        contenu,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="presences-{campagne.reference}.pdf"'
        },
    )
