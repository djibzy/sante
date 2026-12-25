"""Qui a droit à quoi. L'espace privé ne s'ouvre qu'à un professionnel dont le diplôme est vérifié ;
la suspension le ferme à la requête suivante."""

from uuid import UUID

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from professionnels.models import Profil, Reglages, StatutProfil
from socle.db import session_db
from socle.security import Principal, principal_requis


def introuvable(quoi: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{quoi} introuvable")


async def profil_du_compte(session: AsyncSession, compte_id: UUID) -> Profil | None:
    trouve: Profil | None = await session.scalar(
        select(Profil).where(Profil.compte_id == compte_id)
    )
    return trouve


async def professionnel_verifie(
    principal: Principal = Depends(principal_requis), session: AsyncSession = Depends(session_db)
) -> Profil:
    profil = await profil_du_compte(session, principal.id)
    if profil is None or profil.statut != StatutProfil.VALIDE:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Réservé aux professionnels de santé dont le diplôme est vérifié",
        )
    return profil


async def reglages(session: AsyncSession) -> Reglages:
    return await session.get(Reglages, 1) or Reglages(
        id=1,
        depots_ouverts=False,
        lien_telegram="",
        responsable="",
        contact="",
        employeurs_ouverts=False,
        regle_verification="",
    )
