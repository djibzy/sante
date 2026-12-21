"""Retrouver une fiche et vérifier qui y a droit. Une série d'une autre promotion est
« introuvable » : rien ne dit qu'elle existe."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation.models import Inscription, Promotion, Serie, StatutInscription, StatutSerie


def introuvable(quoi: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{quoi} introuvable")


async def promotion(session: AsyncSession, identifiant: UUID) -> Promotion:
    trouvee = await session.get(Promotion, identifiant)
    if trouvee is None:
        raise introuvable("Promotion")
    return trouvee


async def serie(session: AsyncSession, identifiant: UUID, *, verrou: bool = False) -> Serie:
    requete = (
        select(Serie)
        .options(selectinload(Serie.questions), selectinload(Serie.promotion))
        .where(Serie.id == identifiant)
    )
    if verrou:
        requete = requete.with_for_update(of=Serie)
    trouvee = await session.scalar(requete)
    if trouvee is None:
        raise introuvable("Série")
    return trouvee


async def inscription_active(
    session: AsyncSession, promotion_id: UUID, compte_id: UUID
) -> Inscription | None:
    trouvee: Inscription | None = await session.scalar(
        select(Inscription).where(
            Inscription.promotion_id == promotion_id,
            Inscription.compte_id == compte_id,
            Inscription.statut == StatutInscription.ACCEPTEE,
        )
    )
    return trouvee


async def membre(session: AsyncSession, promotion_id: UUID, compte_id: UUID) -> Inscription:
    inscription = await inscription_active(session, promotion_id, compte_id)
    if inscription is None:
        raise introuvable("Promotion")
    return inscription


async def comptes_acceptes(session: AsyncSession, promotion_id: UUID) -> list[UUID]:
    return list(
        await session.scalars(
            select(Inscription.compte_id).where(
                Inscription.promotion_id == promotion_id,
                Inscription.statut == StatutInscription.ACCEPTEE,
            )
        )
    )


async def serie_etudiant(
    session: AsyncSession, identifiant: UUID, compte_id: UUID
) -> tuple[Serie, Inscription]:
    trouvee = await serie(session, identifiant)
    inscription = await inscription_active(session, trouvee.promotion_id, compte_id)
    if inscription is None or trouvee.statut != StatutSerie.PUBLIEE:
        raise introuvable("Série")
    return trouvee, inscription
