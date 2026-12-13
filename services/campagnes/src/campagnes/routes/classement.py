"""Le classement des bénévoles d'une campagne : niveau, fiabilité, qui relancer.

Calculé à chaque lecture à partir des missions et des relevés (`campagnes.niveaux`) : la fiche
du bénévole ne reçoit aucun champ de plus.
"""

from collections import defaultdict
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import acces, horloge, niveaux, vues
from campagnes.acces import Contexte
from campagnes.models import Affectation, Campagne, Profil, ReleveDigital
from campagnes.referentiel import Genre, Presence, StatutMission, StatutReleve
from campagnes.routes import COORDINATEUR, Recherche, contient, parametres
from campagnes.routes.coordination import _habilites
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["coordination"])

# Au-delà, la liste est tronquée : l'essai de charge porte sur 1 000 bénévoles par campagne.
PLAFOND = 2000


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


async def participations(
    session: AsyncSession, campagne: Campagne, genres: tuple[Genre, ...]
) -> dict[UUID, niveaux.Participation]:
    """Ce que chaque bénévole a fait dans la campagne, missions annulées exclues."""
    aujourdhui = horloge.aujourd_hui()
    lignes = await session.execute(
        select(
            Affectation.profil_id,
            Affectation.genre,
            Affectation.jour,
            Affectation.presence,
            ReleveDigital.statut,
            ReleveDigital.publie_le,
        )
        .outerjoin(ReleveDigital, ReleveDigital.affectation_id == Affectation.id)
        .where(
            Affectation.campagne_id == campagne.id,
            Affectation.statut != StatutMission.ANNULEE,
            Affectation.genre.in_([g.value for g in genres]),
        )
    )
    parts: dict[UUID, niveaux.Participation] = defaultdict(niveaux.Participation)
    for profil_id, genre, jour, presence, statut_releve, publie_le in lignes:
        p = parts[profil_id]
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
