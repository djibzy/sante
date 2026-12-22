from datetime import UTC, datetime


def maintenant() -> datetime:
    """L'heure du serveur (remplacée en test). Bamako est à l'heure UTC toute l'année."""
    return datetime.now(UTC)
