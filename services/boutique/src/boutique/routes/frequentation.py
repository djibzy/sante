"""Compteur de visites du site, sans rien garder sur la personne (boutique.frequentation)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from boutique import frequentation
from boutique.commandes.tarifs import aujourd_hui
from socle.db import session_db
from socle.limites import LimiteDebit

routeur = APIRouter(prefix="/api/v1", tags=["fréquentation"])


@routeur.post(
    "/visites",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Une page ouverte ou quittée",
    dependencies=[Depends(LimiteDebit("visites", nombre=600, secondes=60))],
)
async def compter(
    page: str = Query(max_length=140),
    nature: frequentation.Nature = Query("vue"),
    session: AsyncSession = Depends(session_db),
) -> None:
    """Une page inconnue est ignorée sans erreur : le site n'a rien à en faire."""
    if await frequentation.connue(session, page):
        await frequentation.compter(session, page, nature, aujourd_hui())
        await session.commit()
