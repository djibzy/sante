"""Retrouver une fiche et vérifier qui y a droit. Une série d'une autre promotion est
« introuvable » : rien ne dit qu'elle existe.

Un accès est ouvert si l'inscription est acceptée, si le pack payé n'a pas expiré, et si
l'abonnement de l'école, quand la classe en a un, n'est pas terminé."""

from datetime import datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation import passage
from formation.models import (
    Abonnement,
    GenrePromotion,
    Inscription,
    Promotion,
    Question,
    Serie,
    StatutInscription,
    StatutSerie,
)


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
        .options(
            selectinload(Serie.questions).selectinload(Question.fiche),
            selectinload(Serie.promotion),
        )
        .where(Serie.id == identifiant)
    )
    if verrou:
        requete = requete.with_for_update(of=Serie)
    trouvee = await session.scalar(requete)
    if trouvee is None:
        raise introuvable("Série")
    return trouvee


def est_ouvert(instant: datetime) -> ColumnElement[bool]:
    """La condition SQL d'un accès ouvert, sur Inscription."""
    en_pause = (
        select(Promotion.id)
        .join(Abonnement, Abonnement.id == Promotion.abonnement_id)
        .where(Promotion.id == Inscription.promotion_id, Abonnement.fin < instant.date())
        .exists()
    )
    return (
        (Inscription.statut == StatutInscription.ACCEPTEE)
        & (Inscription.expire_le.is_(None) | (Inscription.expire_le > instant))
        & ~en_pause
    )


def etat(inscription: Inscription, instant: datetime) -> str:
    """La même règle sur une fiche chargée avec sa promotion et son abonnement."""
    if inscription.statut != StatutInscription.ACCEPTEE:
        return "ferme"
    if inscription.expire_le is not None and inscription.expire_le <= instant:
        return "expire"
    abonnement = inscription.promotion.abonnement
    if abonnement is not None and abonnement.fin < instant.date():
        return "en_pause"
    return "ouvert"


async def mon_inscription(
    session: AsyncSession, promotion_id: UUID, compte_id: UUID, *, verrou: bool = False
) -> Inscription:
    """L'inscription de cette personne, ouverte ou non ; « introuvable » si elle n'en a pas."""
    requete = (
        select(Inscription)
        .options(selectinload(Inscription.promotion).selectinload(Promotion.abonnement))
        .where(Inscription.promotion_id == promotion_id, Inscription.compte_id == compte_id)
    )
    if verrou:
        requete = requete.with_for_update(of=Inscription)
    trouvee: Inscription | None = await session.scalar(requete)
    if trouvee is None:
        raise introuvable("Promotion")
    return trouvee


def exiger_ouvert(inscription: Inscription) -> None:
    situation = etat(inscription, passage.maintenant())
    if situation == "expire":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Votre accès à ce pack est terminé")
    if situation == "en_pause":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "L'abonnement de votre école est terminé")
    if situation != "ouvert":
        if inscription.promotion.genre == GenrePromotion.PACK:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Ce contenu s'ouvre avec le pack")
        raise introuvable("Promotion")


async def membre(
    session: AsyncSession, promotion_id: UUID, compte_id: UUID, *, verrou: bool = False
) -> Inscription:
    inscription = await mon_inscription(session, promotion_id, compte_id, verrou=verrou)
    exiger_ouvert(inscription)
    return inscription


async def comptes_acceptes(session: AsyncSession, promotion_id: UUID) -> list[UUID]:
    return list(
        await session.scalars(
            select(Inscription.compte_id).where(
                Inscription.promotion_id == promotion_id, est_ouvert(passage.maintenant())
            )
        )
    )


async def serie_etudiant(
    session: AsyncSession, identifiant: UUID, compte_id: UUID
) -> tuple[Serie, Inscription]:
    trouvee = await serie(session, identifiant)
    # Toutes ses questions retirées, une série n'a plus rien à montrer.
    if trouvee.statut != StatutSerie.PUBLIEE or not passage.actives(trouvee):
        raise introuvable("Série")
    try:
        inscription = await mon_inscription(session, trouvee.promotion_id, compte_id)
        if not extrait_ouvert(trouvee, inscription):
            exiger_ouvert(inscription)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_404_NOT_FOUND:
            raise introuvable("Série") from None
        raise
    return trouvee, inscription


def extrait_ouvert(serie: Serie, inscription: Inscription) -> bool:
    """L'extrait d'un pack s'essaie avant de payer, et reste ouvert après la fin de l'accès."""
    return serie.est_libre and inscription.statut != StatutInscription.REFUSEE
