"""Jours fériés du Mali : aucun retour n'est promis ces jours-là.

Les fêtes à date fixe et le lundi de Pâques se calculent. Les fêtes musulmanes (Korité, Tabaski,
Mawloud, baptême du Prophète) dépendent de la lune et de l'annonce officielle : la gestion les
saisit à l'écran, avec tout autre jour chômé.
"""

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from prestations.models import JourFerie

FIXES: dict[tuple[int, int], str] = {
    (1, 1): "Jour de l'an",
    (1, 20): "Fête de l'Armée",
    (3, 26): "Journée des Martyrs",
    (5, 1): "Fête du Travail",
    (5, 25): "Journée de l'Afrique",
    (9, 22): "Fête de l'Indépendance",
    (12, 25): "Noël",
}
# Le plus long délai de retour (14 jours), dimanches et fêtes compris.
HORIZON = timedelta(days=60)


def lundi_de_paques(annee: int) -> date:
    """Calcul grégorien de Pâques (algorithme de Butcher), plus un jour."""
    a, (b, c) = annee % 19, divmod(annee, 100)
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    r = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * r) // 451
    mois, jour = divmod(h + r - 7 * m + 114, 31)
    return date(annee, mois, jour + 1) + timedelta(days=1)


def de_l_annee(annee: int) -> dict[date, str]:
    jours = {date(annee, mois, jour): nom for (mois, jour), nom in FIXES.items()}
    jours[lundi_de_paques(annee)] = "Lundi de Pâques"
    return jours


async def entre(session: AsyncSession, debut: date, fin: date) -> dict[date, str]:
    """Les jours fériés du `debut` au `fin` compris, par date."""
    jours: dict[date, str] = {}
    for annee in range(debut.year, fin.year + 1):
        jours |= de_l_annee(annee)
    saisis = await session.scalars(select(JourFerie).where(JourFerie.jour.between(debut, fin)))
    jours |= {f.jour: f.nom for f in saisis}
    return {jour: nom for jour, nom in sorted(jours.items()) if debut <= jour <= fin}
