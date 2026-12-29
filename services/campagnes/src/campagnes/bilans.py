"""Le bilan d'une campagne : ce qui était prévu, ce qui est déclaré, ce qui est relu. Des totaux
seulement ; un total qui contient « moins de 5 » n'est pas donné exact.

Quand les données nominatives d'une campagne sont effacées (campagnes.conservation), son bilan
est figé juste avant : c'est lui qui se lit ensuite."""

from collections import defaultdict
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import diffusion, digital, engagements, indicateurs, vues
from campagnes.comptages import Cumul, composer
from campagnes.models import Activite, Affectation, Campagne, Contenu
from campagnes.referentiel import (
    LIBELLES_MISSION,
    Genre,
    NatureActivite,
    Presence,
    StatutActivite,
    StatutContenu,
    StatutMission,
)

LECTURE = (
    "Participations et vues ne sont pas des personnes différentes. Présences et heures sont "
    "déclarées par la coordination, sans contrôle indépendant."
)


# Un bilan figé avant ces rubriques ne les porte pas : elles se lisent alors « non mesurées ».
RUBRIQUES_RECENTES: dict[str, Any] = {
    "formations": None,
    "directs": None,
    "creations": None,
    "contenus": None,
    "avis": None,
    "indicateurs": None,
}


def _activites(activites: list[Activite]) -> dict[str, Any]:
    """Les activités d'une nature : combien, combien tenues, combien de participations."""
    tenues = [a for a in activites if a.statut != StatutActivite.ANNULEE]
    observe = Cumul()
    for activite in tenues:
        if activite.statut == StatutActivite.REALISEE:
            observe.ajouter(composer(activite.observe, activite.observe_petit))
    return {
        "nombre": len(tenues),
        "realisees": sum(1 for a in tenues if a.statut == StatutActivite.REALISEE),
        "annulees": len(activites) - len(tenues),
        "participations_prevues": sum(a.prevu or 0 for a in tenues),
        "participations_observees": observe.vue(),
    }


async def calculer(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    """Les totaux, calculés sur les fiches présentes. Tout y est nombre ou libellé : le
    résultat peut être gardé tel quel."""
    activites = list(
        await session.scalars(select(Activite).where(Activite.campagne_id == campagne.id))
    )
    par_nature = {nature: [a for a in activites if a.nature == nature] for nature in NatureActivite}
    # Formé : présent à une formation, d'après la coordination.
    formes = await session.scalar(
        select(func.count(func.distinct(Affectation.profil_id)))
        .join(Activite, Activite.id == Affectation.activite_id)
        .where(
            Affectation.campagne_id == campagne.id,
            Activite.nature == NatureActivite.FORMATION,
            Affectation.presence == Presence.PRESENT,
        )
    )
    contenus: dict[str, int] = defaultdict(int)
    for statut_contenu, nombre in await session.execute(
        select(Contenu.statut, func.count())
        .where(Contenu.campagne_id == campagne.id)
        .group_by(Contenu.statut)
    ):
        contenus[statut_contenu] = nombre
    publies = (await diffusion.lire(session, [campagne])).jours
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
        # Les séances avec le public. Formations et directs ont leur rubrique : un bénévole
        # formé ou une vue en direct n'est pas une participation de proximité.
        "activites": _activites(par_nature[NatureActivite.TERRAIN]),
        "formations": {
            **_activites(par_nature[NatureActivite.FORMATION]),
            "benevoles_formes": formes or 0,
        },
        "directs": _activites(par_nature[NatureActivite.DIRECT]),
        "creations": _activites(par_nature[NatureActivite.CREATION]),
        "contenus": {
            "nombre": sum(contenus.values()),
            "prets": contenus[StatutContenu.PRET] + contenus[StatutContenu.PUBLIE],
            # Un texte est publié quand sa mission s'est ouverte aux bénévoles.
            "publies": len(publies),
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
        "avis": await engagements.avis(session, campagne),
        "indicateurs": await indicateurs.tableau(session, campagne),
        "lecture": LECTURE,
    }


async def lire(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    """Le bilan tel qu'il se lit : figé si les données nominatives sont effacées."""
    totaux = campagne.bilan_fige or await calculer(session, campagne)
    return {
        "campagne": vues.campagne_resume(campagne),
        **RUBRIQUES_RECENTES,
        **totaux,
        "fige_le": campagne.nominatif_efface_le if campagne.bilan_fige else None,
    }


async def synthese_digitale(session: AsyncSession, campagne: Campagne) -> dict[str, Any]:
    """La synthèse digitale : celle du bilan figé une fois les relevés effacés."""
    if campagne.bilan_fige:
        figee: dict[str, Any] = campagne.bilan_fige["digital"]
        return figee
    return await digital.synthese(session, campagne)
