"""L'heure du service. Le Mali est à l'heure UTC toute l'année : le « jour » d'un plan ou d'une
publication est donc le jour UTC."""

from datetime import UTC, date, datetime


def maintenant() -> datetime:
    return datetime.now(UTC)


def aujourd_hui() -> date:
    return maintenant().date()
