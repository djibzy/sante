"""Le bilan d'une campagne : ce qui était prévu, ce qui est déclaré, ce qui est relu. Des totaux
seulement ; un total qui contient « moins de 5 » n'est pas donné exact.

Quand les données nominatives d'une campagne sont effacées (campagnes.conservation), son bilan
est figé juste avant : c'est lui qui se lit ensuite."""

from collections import defaultdict
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import digital, vues
from campagnes.comptages import Cumul, composer
from campagnes.models import Activite, Affectation, Campagne
from campagnes.referentiel import LIBELLES_MISSION, Genre, StatutActivite, StatutMission

LECTURE = (
    "Participations et vues ne sont pas des personnes différentes. Présences et heures sont "
    "déclarées par la coordination, sans contrôle indépendant."
)


async def calculer(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    """Les totaux, calculés sur les fiches présentes. Tout y est nombre ou libellé : le
    résultat peut être gardé tel quel."""
    activites = list(
        await session.scalars(select(Activite).where(Activite.campagne_id == campagne.id))
    )
    tenues = [a for a in activites if a.statut != StatutActivite.ANNULEE]
    observe = Cumul()
    for activite in tenues:
        if activite.statut == StatutActivite.REALISEE:
            observe.ajouter(composer(activite.observe, activite.observe_petit))
    missions: dict[str, dict[str, int]] = {g.value: defaultdict(int) for g in Genre}
    for genre, statut, nombre in await session.execute(
        select(Affectation.genre, Affectation.statut, func.count())
        .where(Affectation.campagne_id == campagne.id)
        .group_by(Affectation.genre, Affectation.statut)
    ):
        missions[genre][statut] = nombre
    mobilises, heures = (
        await session.execute(
            select(
                func.count(func.distinct(Affectation.profil_id)),
                func.coalesce(
                    func.sum(Affectation.heures).filter(
                        Affectation.statut == StatutMission.REALISEE
                    ),
                    0,
                ),
            ).where(
                Affectation.campagne_id == campagne.id,
                Affectation.statut != StatutMission.ANNULEE,
            )
        )
    ).one()
    return {
        "activites": {
            "nombre": len(tenues),
            "realisees": sum(1 for a in tenues if a.statut == StatutActivite.REALISEE),
            "annulees": len(activites) - len(tenues),
            "participations_prevues": sum(a.prevu or 0 for a in tenues),
            "participations_observees": observe.vue(),
        },
        "missions": {
            genre: [
                {"statut": s.value, "libelle": LIBELLES_MISSION[s], "nombre": par_statut[s.value]}
                for s in StatutMission
            ]
            for genre, par_statut in missions.items()
        },
        "benevoles_mobilises": mobilises,
        "heures_declarees": float(heures or 0),
        "digital": await digital.synthese(session, campagne),
        "lecture": LECTURE,
    }


async def lire(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    """Le bilan tel qu'il se lit : figé si les données nominatives sont effacées."""
    totaux = campagne.bilan_fige or await calculer(session, campagne)
    return {
        "campagne": vues.campagne_resume(campagne),
        **totaux,
        "fige_le": campagne.nominatif_efface_le if campagne.bilan_fige else None,
    }


async def synthese_digitale(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    """La synthèse digitale : celle du bilan figé une fois les relevés effacés."""
    if campagne.bilan_fige:
        figee: dict[str, Any] = campagne.bilan_fige["digital"]
        return figee
    return await digital.synthese(session, campagne)
