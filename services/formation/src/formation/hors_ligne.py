"""S'entraîner sans réseau : un exercice part entier sur le téléphone, avec ses corrections ; les
réponses reviennent au retour du réseau. La note se calcule ici, jamais sur le téléphone."""

import base64
from datetime import datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from formation import passage
from formation.models import Media, Reponse, Serie, Tentative, TypeSerie
from formation.schemas import EnvoiHorsLigne, PaquetHorsLigne, QuestionHorsLigne, SerieResume


def verifier(serie: Serie, instant: datetime) -> None:
    if serie.type != TypeSerie.EXERCICE:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Seul un exercice se garde : un quiz demande le réseau"
        )
    if instant < serie.ouvre_le:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette série n'est pas encore ouverte")
    if passage.est_fermee(serie, instant):
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette série est fermée")


async def paquet(session: AsyncSession, serie: Serie) -> PaquetHorsLigne:
    questions = passage.actives(serie)
    images = {
        m.id: f"data:{m.type_mime};base64,{base64.b64encode(m.contenu).decode()}"
        for m in await session.scalars(
            select(Media).where(Media.id.in_([q.image_id for q in questions if q.image_id]))
        )
    }
    return PaquetHorsLigne(
        serie=SerieResume.model_validate(serie),
        promotion_id=serie.promotion_id,
        questions=[
            QuestionHorsLigne(
                **passage.corrige(q).model_dump(),
                image=images.get(q.image_id, "") if q.image_id else "",
            )
            for q in questions
        ],
    )


async def recevoir(
    session: AsyncSession,
    serie: Serie,
    inscription_id: UUID,
    envoi: EnvoiHorsLigne,
    instant: datetime,
) -> Tentative:
    """Un passage complet, daté de sa réception : l'heure du téléphone ne prouve rien, et un
    exercice n'est pas classé. Une question sans réponse, ou ajoutée depuis, compte fausse."""
    ancien = await passage.tentative(session, serie.id, inscription_id)
    if ancien is not None and ancien.envoi_id == envoi.envoi_id:
        return ancien
    donnees = {r.question_id: r.choix for r in envoi.reponses}
    essai = passage.nouvelle(serie, inscription_id, instant)
    essai.envoi_id = envoi.envoi_id
    if ancien is not None:
        essai.deja_terminee = ancien.deja_terminee or ancien.terminee_le is not None
        essai.meilleur_score = ancien.meilleur_score
        await session.delete(ancien)
        await session.flush()
    for question in passage.actives(serie):
        choisis = passage.choix_valides(question, donnees.get(question.id, []))
        essai.reponses.append(
            Reponse(
                question_id=question.id,
                servie_le=instant,
                repondue_le=instant,
                choix=choisis,
                correcte=choisis == list(question.bonnes),
                hors_delai=False,
            )
        )
    passage.clore(essai, instant)
    session.add(essai)
    await session.flush()
    return essai
