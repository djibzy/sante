"""Qui travaille encore : la date de la dernière réponse et les semaines de travail, rien de plus.
On y lit combien d'étudiants reviennent la troisième semaine, et qui relancer doucement."""

from datetime import date, datetime, timedelta

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from formation.models import Activite, Inscription


def lundi(instant: datetime) -> date:
    jour = instant.date()
    return jour - timedelta(days=jour.weekday())


async def noter(session: AsyncSession, inscription: Inscription, instant: datetime) -> None:
    """Une écriture par jour et par étudiant au plus."""
    if inscription.active_le is not None and inscription.active_le.date() == instant.date():
        return
    inscription.active_le = instant
    await session.execute(
        insert(Activite)
        .values(inscription_id=inscription.id, semaine=lundi(instant))
        .on_conflict_do_nothing()
    )
