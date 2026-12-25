"""Les places d'une école abonnée : comptées sur toutes ses classes, sous le verrou de
l'abonnement pour que deux acceptations simultanées ne prennent pas la même place."""

import secrets
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from formation import acces
from formation.models import (
    Abonnement,
    GenrePromotion,
    Inscription,
    Promotion,
    StatutInscription,
)

# Sans 0, O, 1, I ni L : un code se dicte et se recopie sans erreur.
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def nouveau_code(longueur: int = 8) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(longueur))


async def verrouiller(session: AsyncSession, identifiant: UUID) -> Abonnement:
    trouve = await session.scalar(
        select(Abonnement)
        .where(Abonnement.id == identifiant)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if trouve is None:
        raise acces.introuvable("Abonnement")
    return trouve


async def acceptes(session: AsyncSession, *conditions: object) -> int:
    return (
        await session.scalar(
            select(func.count())
            .select_from(Inscription)
            .join(Promotion, Promotion.id == Inscription.promotion_id)
            .where(Inscription.statut == StatutInscription.ACCEPTEE, *conditions)  # type: ignore[arg-type]
        )
        or 0
    )


async def prises(session: AsyncSession, abonnement_id: UUID) -> int:
    """Une classe archivée rend ses places."""
    return await acceptes(
        session, Promotion.abonnement_id == abonnement_id, Promotion.archivee_le.is_(None)
    )


def exiger_places(abonnement: Abonnement, prises: int) -> None:
    if prises > abonnement.places:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"L'abonnement compte {abonnement.places} places, il en faudrait {prises}",
        )


async def verifier_place(session: AsyncSession, inscription: Inscription) -> None:
    """Avant d'accepter quelqu'un : un pack demande un paiement, une école abonnée une place."""
    if inscription.promotion.genre == GenrePromotion.PACK:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Un pack s'ouvre en enregistrant le paiement reçu"
        )
    if (
        inscription.promotion.abonnement_id is None
        or inscription.statut == StatutInscription.ACCEPTEE
    ):
        return
    abonnement = await verrouiller(session, inscription.promotion.abonnement_id)
    exiger_places(abonnement, await prises(session, abonnement.id) + 1)
