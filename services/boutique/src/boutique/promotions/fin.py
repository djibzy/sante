"""Fin des promotions : le lendemain du dernier jour, le prix barré redevient le prix de vente.

Bamako vit à l'heure UTC toute l'année ; « aujourd'hui » est donc la date UTC. La boucle de
``boutique.envoi`` appelle ``terminer`` régulièrement ; chaque fin est journalisée, sans acteur.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from boutique.models import JournalAudit, Produit
from socle.audit import journaliser


def aujourd_hui() -> date:
    return datetime.now(UTC).date()


@dataclass
class Bilan:
    terminees: int = 0


async def terminer_dans(session: AsyncSession, jour: date | None = None) -> int:
    """Remet le prix normal des produits dont la promotion a pris fin avant ``jour``."""
    jour = jour or aujourd_hui()
    produits = await session.scalars(
        select(Produit)
        .where(Produit.promo_jusqu_au < jour, Produit.prix_avant_promo.is_not(None))
        .with_for_update(skip_locked=True)
    )
    nombre = 0
    for produit in produits:
        prix_promo = produit.prix_public
        produit.prix_public = produit.prix_avant_promo
        produit.prix_avant_promo = None
        fin = produit.promo_jusqu_au
        produit.promo_jusqu_au = None
        journaliser(
            session,
            JournalAudit,
            action="produit.promo_terminee",
            acteur_id=None,
            objet_type="produit",
            objet_id=produit.id,
            details={"prix_promo": prix_promo, "prix": produit.prix_public, "fin": str(fin)},
        )
        nombre += 1
    return nombre


async def terminer(sessions: async_sessionmaker[AsyncSession], jour: date | None = None) -> Bilan:
    async with sessions() as session:
        nombre = await terminer_dans(session, jour)
        await session.commit()
    return Bilan(terminees=nombre)
