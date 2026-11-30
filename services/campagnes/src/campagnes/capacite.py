"""Plafonds vérifiés à coût constant : un compteur par type de fiche, mis à jour dans la
transaction qui crée la fiche. Aucun recomptage de table, quel que soit le volume."""

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_RESERVER = text(
    "INSERT INTO compteurs (cle, valeur) VALUES (:cle, :nombre) "
    "ON CONFLICT (cle) DO UPDATE SET valeur = compteurs.valeur + :nombre "
    "WHERE compteurs.valeur + :nombre <= :limite RETURNING valeur"
)


async def reserver(
    session: AsyncSession, cle: str, limite: int, message: str, nombre: int = 1
) -> int:
    """Compte `nombre` fiches de plus, ou refuse si le plafond serait dépassé. À appeler dans
    la transaction de création : un échec plus loin annule aussi le compteur."""
    if nombre > limite:
        raise HTTPException(status.HTTP_409_CONFLICT, message)
    valeur = (
        await session.execute(_RESERVER, {"cle": cle, "nombre": nombre, "limite": limite})
    ).scalar_one_or_none()
    if valeur is None:
        raise HTTPException(status.HTTP_409_CONFLICT, message)
    return int(valeur)


async def liberer(session: AsyncSession, cle: str, nombre: int = 1) -> None:
    """Rend `nombre` places quand des fiches sont effacées, dans la même transaction."""
    if nombre > 0:
        await session.execute(
            text("UPDATE compteurs SET valeur = GREATEST(valeur - :nombre, 0) WHERE cle = :cle"),
            {"cle": cle, "nombre": nombre},
        )


async def valeur(session: AsyncSession, cle: str) -> int:
    resultat = await session.execute(
        text("SELECT valeur FROM compteurs WHERE cle = :cle"), {"cle": cle}
    )
    return int(resultat.scalar_one_or_none() or 0)
