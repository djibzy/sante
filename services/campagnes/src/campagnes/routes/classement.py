"""Le classement des bénévoles d'une campagne : niveau, fiabilité, qui relancer.

Calculé à chaque lecture à partir des missions et des relevés (`campagnes.niveaux`) : la fiche
du bénévole ne reçoit aucun champ de plus.
"""

from collections import defaultdict
from collections.abc import Iterable
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, horloge, niveaux, vues
from campagnes.acces import Contexte
from campagnes.models import Affectation, Campagne, Profil, ReleveDigital
from campagnes.referentiel import Genre, Presence, StatutDemande, StatutMission, StatutReleve
from campagnes.routes import COORDINATEUR, Recherche, contient, parametres
from campagnes.routes.coordination import _habilites, _visibles
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["coordination"])

# Au-delà, la liste est tronquée : l'essai de charge porte sur 1 000 bénévoles par campagne.
PLAFOND = 2000
# Les premiers seulement : de quoi choisir, pas un second annuaire.
PRIORITAIRES = 100


@routeur.get(
    "/campagnes/{reference}/classement",
    summary="Les bénévoles de la campagne classés par niveau, et ceux à relancer",
)
async def classement(
    reference: str,
    request: Request,
    activite: Literal["tout", "terrain", "digital"] = "tout",
    tri: Literal["niveau", "relancer", "nom"] = "niveau",
    q: Recherche = "",
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """`activite` ne compte que le terrain, ou que le digital ; `tri` met en tête les plus
    actifs (« niveau »), ceux qui ont le plus de raisons d'être relancés, ou l'ordre alphabétique.
    `q` cherche dans le nom, la zone et l'équipe."""
    campagne = await acces.campagne(session, ctx, reference)
    acces.nominatif_ouvert(campagne, parametres(request))
    profils_req = select(Profil).where(
        Profil.efface_le.is_(None),
        or_(
            Profil.id.in_(_habilites([campagne.id])),
            Profil.id.in_(
                select(Affectation.profil_id).where(Affectation.campagne_id == campagne.id)
            ),
        ),
    )
    if q.strip():
        motif = contient(q.strip())
        profils_req = profils_req.where(
            or_(
                (Profil.prenom + " " + Profil.nom).ilike(motif, escape="\\"),
                Profil.zone.ilike(motif, escape="\\"),
                Profil.equipe.ilike(motif, escape="\\"),
            )
        )
    profils = list(await session.scalars(profils_req.limit(PLAFOND + 1)))
    tronque = len(profils) > PLAFOND
    profils = profils[:PLAFOND]

    genres = {
        "tout": (Genre.PHYSIQUE, Genre.DIGITALE),
        "terrain": (Genre.PHYSIQUE,),
        "digital": (Genre.DIGITALE,),
    }[activite]
    parts = await participations(session, campagne, genres)

    benevoles = [vues.classement_benevole(pr, parts[pr.id]) for pr in profils]
    if tri == "nom":
        benevoles.sort(key=lambda b: (b["nom"].lower(), b["prenom"].lower()))
    elif tri == "relancer":
        benevoles.sort(key=lambda b: (-len(b["a_relancer"]), b["points"], b["nom"].lower()))
    else:
        benevoles.sort(key=lambda b: (-b["points"], -(b["fiabilite"] or 0), b["nom"].lower()))
    repartition: dict[str, int] = defaultdict(int)
    for b in benevoles:
        repartition[b["niveau"]] += 1
    return {
        "benevoles": benevoles,
        "tronque": tronque,
        "repartition": [
            {"niveau": cle, "libelle": libelle, "nombre": repartition.get(cle, 0)}
            for cle, libelle in niveaux.LIBELLES_NIVEAU.items()
        ],
        "a_relancer": sum(1 for b in benevoles if b["a_relancer"]),
        "bareme": (
            "Présence notée : 3 points. Publication relue : 3 ; déclarée, pas encore relue : 1. "
            "Absence : −2. Publication passée sans preuve : −1. Débutant dès 1 point, actif dès "
            "6, pilier dès 15."
        ),
    }


@routeur.get(
    "/campagnes/{reference}/prioritaires",
    summary="Pour une campagne rémunérée : les bénévoles qui ont le plus de points",
)
async def prioritaires(
    reference: str,
    request: Request,
    ctx: Contexte = Depends(COORDINATEUR),
    session: AsyncSession = Depends(session_db),
) -> dict[str, Any]:
    """Les bénévoles approuvés de l'annuaire que je vois, classés par points toutes campagnes
    réunies : ceux qui ont le plus tenu passent d'abord sur une campagne rémunérée. Rien n'est
    gardé : les points se recalculent à chaque lecture."""
    campagne = await acces.campagne(session, ctx, reference)
    acces.nominatif_ouvert(campagne, parametres(request))
    requete = select(Profil).where(
        Profil.efface_le.is_(None), Profil.statut_demande == StatutDemande.APPROUVEE
    )
    perimetre = _visibles(ctx)
    if perimetre is not None:
        requete = requete.where(perimetre)
    profils = list(await session.scalars(requete.limit(PLAFOND)))
    points = await points_cumules(session, (p.id for p in profils))
    dedans = set(
        await session.scalars(
            select(Affectation.profil_id)
            .where(Affectation.campagne_id == campagne.id)
            .union(_habilites([campagne.id]))
        )
    )
    classes = sorted(
        (p for p in profils if points.get(p.id)),
        key=lambda p: (-points[p.id], p.nom.lower(), p.prenom.lower()),
    )[:PRIORITAIRES]
    return {
        "remuneree": campagne.remuneree,
        "benevoles": [
            {
                "id": p.id,
                "prenom": p.prenom,
                "nom": p.nom,
                "telephone": p.telephone,
                "zone": p.zone,
                "points": points[p.id],
                "dans_la_campagne": p.id in dedans,
            }
            for p in classes
        ],
        "regle": (
            "Points gagnés dans toutes les campagnes : présence notée 3, publication relue 3, "
            "déclarée 1 ; absence −2, publication sans preuve −1. Les plus hauts d'abord."
        ),
    }


async def participations(
    session: AsyncSession,
    campagne: Campagne,
    genres: tuple[Genre, ...] = (Genre.PHYSIQUE, Genre.DIGITALE),
    profil_id: UUID | None = None,
) -> dict[UUID, niveaux.Participation]:
    """Ce que chaque bénévole a fait dans la campagne, missions annulées exclues."""
    conditions: list[Any] = [
        Affectation.campagne_id == campagne.id,
        Affectation.genre.in_([g.value for g in genres]),
    ]
    if profil_id is not None:
        conditions.append(Affectation.profil_id == profil_id)
    parts: dict[UUID, niveaux.Participation] = defaultdict(niveaux.Participation)
    for (_, profil), part in (await _compter(session, conditions)).items():
        parts[profil] = part
    return parts


async def points_cumules(session: AsyncSession, profil_ids: Iterable[UUID]) -> dict[UUID, int]:
    """Les points de chaque bénévole, toutes campagnes réunies : la somme des points gagnés dans
    chacune (une campagne mal partie ne retire rien aux autres). Ils départagent les bénévoles
    pour une campagne rémunérée."""
    ids = list(set(profil_ids))
    if not ids:
        return {}
    totaux: dict[UUID, int] = dict.fromkeys(ids, 0)
    for (_, profil), part in (await _compter(session, [Affectation.profil_id.in_(ids)])).items():
        totaux[profil] += part.points
    return totaux


async def _compter(
    session: AsyncSession, conditions: list[Any]
) -> dict[tuple[UUID, UUID], niveaux.Participation]:
    """La participation par campagne et par bénévole, missions annulées exclues."""
    aujourdhui = horloge.aujourd_hui()
    lignes = await session.execute(
        select(
            Affectation.campagne_id,
            Affectation.profil_id,
            Affectation.genre,
            Affectation.jour,
            Affectation.presence,
            ReleveDigital.statut,
            ReleveDigital.publie_le,
        )
        .outerjoin(ReleveDigital, ReleveDigital.affectation_id == Affectation.id)
        .where(Affectation.statut != StatutMission.ANNULEE, *conditions)
    )
    parts: dict[tuple[UUID, UUID], niveaux.Participation] = defaultdict(niveaux.Participation)
    for campagne_id, profil_id, genre, jour, presence, statut_releve, publie_le in lignes:
        p = parts[(campagne_id, profil_id)]
        passee = jour is not None and jour < aujourdhui
        fait: Any = None
        if genre == Genre.PHYSIQUE:
            p.terrain += 1
            p.terrain_passees += passee
            if presence == Presence.PRESENT:
                p.presences += 1
                fait = jour
            elif presence == Presence.ABSENT:
                p.absences += 1
        else:
            p.digitales += 1
            p.digitales_passees += passee
            if statut_releve is None:
                p.preuves_manquantes += passee
            else:
                p.preuves += 1
                p.preuves_relues += statut_releve == StatutReleve.RELU
                p.preuves_rejetees += statut_releve == StatutReleve.REJETE
                fait = publie_le.date() if publie_le else jour
        if fait and (p.derniere is None or fait > p.derniere):
            p.derniere = fait
    return parts
