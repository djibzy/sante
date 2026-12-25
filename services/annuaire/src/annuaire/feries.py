"""Les jours fériés du Mali. Ceux à date fixe et le lundi de Pâques se calculent ; les fêtes
musulmanes dépendent de la lune et sont saisies par la gestion quand leur date est annoncée."""

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from annuaire.models import JourFerie

FIXES = {
    (1, 1): "Jour de l'an",
    (1, 20): "Fête de l'armée",
    (3, 26): "Journée des martyrs",
    (5, 1): "Fête du travail",
    (5, 25): "Journée de l'Afrique",
    (9, 22): "Fête de l'indépendance",
    (12, 25): "Noël",
}


def paques(annee: int) -> date:
    """Le dimanche de Pâques (calendrier grégorien, algorithme de Meeus)."""
    a, b, c = annee % 19, annee // 100, annee % 100
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    mois, jour = divmod(h + m - 7 * n + 114, 31)
    return date(annee, mois, jour + 1)


def fixes(annee: int) -> dict[date, str]:
    jours = {date(annee, mois, jour): nom for (mois, jour), nom in FIXES.items()}
    return {**jours, paques(annee) + timedelta(days=1): "Lundi de Pâques"}


async def autour(session: AsyncSession, jour: date) -> dict[date, str]:
    """Les fêtes de la veille et du jour : une garde commencée la veille peut finir ce matin."""
    veille = jour - timedelta(days=1)
    saisis = await session.scalars(select(JourFerie).where(JourFerie.jour.in_([veille, jour])))
    connus = {**fixes(veille.year), **fixes(jour.year), **{f.jour: f.nom for f in saisis}}
    return {j: connus[j] for j in (veille, jour) if j in connus}
