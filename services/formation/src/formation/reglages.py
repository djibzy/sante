"""Les réglages que l'équipe écrit à l'écran : une seule ligne, créée au premier besoin."""

from datetime import datetime

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from formation.models import Reglages


async def lire(session: AsyncSession, *, verrou: bool = False) -> Reglages:
    trouves = await session.get(Reglages, 1, with_for_update=verrou, populate_existing=True)
    if trouves is None:
        await session.execute(insert(Reglages).values(id=1).on_conflict_do_nothing())
        trouves = await session.get(Reglages, 1, with_for_update=verrou, populate_existing=True)
        assert trouves is not None
    return trouves


async def noter_passage(session: AsyncSession, instant: datetime) -> None:
    """Le programme des rappels est passé : s'il s'arrête, l'écran des réglages le dit."""
    await session.execute(
        insert(Reglages)
        .values(id=1, rappels_passes_le=instant)
        .on_conflict_do_update(index_elements=[Reglages.id], set_={"rappels_passes_le": instant})
    )
