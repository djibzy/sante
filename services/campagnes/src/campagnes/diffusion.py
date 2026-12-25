"""Ce qui est vraiment diffusé : un texte est publié quand sa mission s'est ouverte aux bénévoles,
sans que personne ait à revenir le marquer « Publié ».

Un texte marqué « Publié » à la main (diffusé hors des missions, avec son lien) le reste, à son
jour de diffusion. Un texte dont toutes les missions sont programmées pour plus tard ne se montre
ni dans la Bibliothèque ni dans les fichiers remis : il sortirait avant l'heure choisie.
"""

from collections.abc import Collection
from dataclasses import dataclass, field
from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from campagnes import horloge
from campagnes.models import Campagne, Contenu, OffreDigitale, PlanDigital
from campagnes.referentiel import Cycle, StatutContenu, StatutPlan

NON_LANCEES = (Cycle.BROUILLON, Cycle.PRET)


@dataclass
class Diffusion:
    """Pour une ou plusieurs campagnes : le premier jour de diffusion de chaque texte publié, et
    les textes qui attendent l'ouverture de leur mission."""

    jours: dict[UUID, date] = field(default_factory=dict)
    en_attente: set[UUID] = field(default_factory=set)


async def lire(session: AsyncSession, campagnes: Collection[Campagne]) -> Diffusion:
    resultat = Diffusion()
    if not campagnes:
        return resultat
    maintenant = horloge.maintenant()
    ids = [c.id for c in campagnes]
    lancees = {c.id for c in campagnes if c.cycle not in NON_LANCEES}

    def note(contenu_id: UUID, jour: date) -> None:
        connu = resultat.jours.get(contenu_id)
        resultat.jours[contenu_id] = min(connu, jour) if connu else jour

    for contenu_id, publie_le in await session.execute(
        select(Contenu.id, Contenu.publie_le).where(
            Contenu.campagne_id.in_(ids), Contenu.statut == StatutContenu.PUBLIE
        )
    ):
        note(contenu_id, publie_le or maintenant.date())

    ouverts: set[UUID] = set(resultat.jours)
    attendent: set[UUID] = set()
    for contenu_id, campagne_id, statut, jour, ouvre_le, modifie_le in await session.execute(
        select(
            OffreDigitale.contenu_id,
            PlanDigital.campagne_id,
            PlanDigital.statut,
            PlanDigital.jour,
            PlanDigital.ouvre_le,
            PlanDigital.modifie_le,
        )
        .join(PlanDigital, PlanDigital.id == OffreDigitale.plan_id)
        .where(
            PlanDigital.campagne_id.in_(ids),
            PlanDigital.statut.in_((StatutPlan.PUBLIE, StatutPlan.FERME)),
        )
    ):
        if ouvre_le is not None and ouvre_le > maintenant:
            attendent.add(contenu_id)
            continue
        if statut == StatutPlan.FERME and ouvre_le is not None and modifie_le < ouvre_le:
            continue  # fermée avant de s'ouvrir : personne ne l'a reçue
        ouverts.add(contenu_id)
        premier = ouvre_le.date() if ouvre_le is not None else jour
        if campagne_id in lancees and premier <= maintenant.date():
            note(contenu_id, premier)
    resultat.en_attente = attendent - ouverts
    return resultat
