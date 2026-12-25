"""Réviser : une question à la fois, choisie par le serveur (voir formation.revision)."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation import acces, activite, passage, revision, suivi
from formation.models import Question, Serie
from formation.schemas import Correction, CorrectionRevision, EnvoiReponse, EtatRevision
from socle.db import session_db
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1/promotions/{promotion_id}/revision", tags=["révision"])


@routeur.get("", summary="Où j'en suis, et la question à réviser")
async def etat(
    promotion_id: UUID,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> EtatRevision:
    moi = await acces.membre(session, promotion_id, principal.id)
    instant = passage.maintenant()
    await suivi.clore_les_oubliees(session, promotion_id, instant)
    return await revision.etat(session, promotion_id, moi.id, instant)


@routeur.post("", summary="Répondre à une question de révision")
async def repondre(
    promotion_id: UUID,
    envoi: EnvoiReponse,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> CorrectionRevision:
    moi = await acces.membre(session, promotion_id, principal.id, verrou=True)
    instant = passage.maintenant()
    question = await session.scalar(
        select(Question)
        .options(selectinload(Question.fiche))
        .join(Serie, Serie.id == Question.serie_id)
        .where(Question.id == envoi.question_id, revision.permises(promotion_id, moi.id, instant))
    )
    if question is None:
        raise acces.introuvable("Question")
    choisis = passage.choix_valides(question, envoi.choix)
    juste = choisis == list(question.bonnes)
    revoir_le = await revision.noter(session, moi.id, question.id, juste, instant)
    await activite.noter(session, moi, instant)
    await session.commit()
    return CorrectionRevision(
        correction=Correction(
            **passage.corrige(question).model_dump(),
            votre_choix=choisis,
            correcte=juste,
            hors_delai=False,
        ),
        revoir_le=revoir_le,
    )
