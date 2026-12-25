"""Ce qui tourne à côté du service : chaque minute, les ventes dites au stock de Bibou et les
commandes oubliées rappelées (marche.rappels) ; régulièrement, le catalogue de Bibou relu ; chaque
jour, l'entretien des données (marche.donnees).

    python -m marche.taches
"""

import asyncio
import logging
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from marche import bibou, donnees, rappels
from marche.commandes import maintenant
from marche.config import ParametresMarche
from socle.db import creer_moteur, fabrique_sessions
from socle.journaux import configurer_journaux

journal = logging.getLogger("marche.taches")


async def passer(
    sessions: async_sessionmaker[AsyncSession], parametres: ParametresMarche, fait_le: date | None
) -> date:
    """Un passage ; renvoie le jour du dernier entretien."""
    if parametres.url_bibou:
        try:
            async with sessions() as session:
                bilan = await bibou.synchroniser(session, parametres)
                await session.commit()
            journal.info("Bibou : %s produits en vente", bilan.en_vente)
        except bibou.BibouInjoignable as exc:
            journal.warning("Bibou ne répond pas (%s) : catalogue inchangé", exc)
    aujourdhui = maintenant().date()
    if fait_le != aujourdhui:
        async with sessions() as session:
            nombre = await donnees.entretenir(session, parametres.conservation_mois)
            await session.commit()
        if nombre:
            journal.info("Commandes anonymisées : %s", nombre)
    return aujourdhui


async def principal() -> None:
    configurer_journaux("marche-taches")
    parametres = ParametresMarche()
    sessions = fabrique_sessions(creer_moteur(parametres.database_url))
    fait_le: date | None = None
    minutes = 0  # avant la prochaine relecture du catalogue
    while True:
        try:
            # Les ventes d'abord : le catalogue relu juste après en tient compte.
            await bibou.dire_les_ventes(sessions, parametres)
            await rappels.rappeler(sessions, parametres)
            if minutes <= 0:
                fait_le = await passer(sessions, parametres, fait_le)
                minutes = parametres.bibou_minutes
        except Exception:  # noqa: BLE001 - base pas encore prête : nouvel essai bientôt
            journal.exception("Passage interrompu")
        minutes -= 1
        await asyncio.sleep(60)


if __name__ == "__main__":
    asyncio.run(principal())
