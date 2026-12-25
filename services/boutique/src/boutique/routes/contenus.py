"""Ce que l'équipe écrit elle-même sur le site : questions fréquentes, coffrets à offrir, messages
vocaux. Le site est livré avec ses propres questions et coffrets : une clé les remplace ou les
cache, sans clé un contenu s'ajoute."""

from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from boutique import messages_vocaux
from boutique.config import ParametresBoutique
from boutique.equipe.autorisations import Autorisation, exiger
from boutique.messages_vocaux import Place
from boutique.models import (
    CATEGORIE_LIBRE,
    CoffretBoutique,
    JournalAudit,
    Produit,
    QuestionBoutique,
)
from socle.audit import journaliser
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1", tags=["contenus"])
equipe = exiger(Autorisation.CATALOGUE)
_409 = status.HTTP_409_CONFLICT
_422 = status.HTTP_422_UNPROCESSABLE_CONTENT
CLE = r"^[a-z0-9-]+$"
Teinte = Literal["peche", "menthe", "rose", "lilas"]


class EcrireQuestion(BaseModel):
    cle: str | None = Field(None, max_length=60, pattern=CLE, description="Question remplacée")
    groupe: str = Field(min_length=2, max_length=60)
    question: str = Field(min_length=5, max_length=200)
    reponse: str = Field(min_length=2, max_length=2000)
    position: int = Field(0, ge=0, le=1000)
    est_visible: bool = True

    @field_validator("groupe", "question", "reponse")
    @classmethod
    def _sans_bords(cls, valeur: str) -> str:
        return valeur.strip()


class QuestionVue(EcrireQuestion):
    model_config = ConfigDict(from_attributes=True)

    id: UUID


class Questions(BaseModel):
    questions: list[QuestionVue]
    masquees: list[str] = Field(description="Clés des questions du site que l'équipe a cachées")


class EcrireCoffret(BaseModel):
    cle: str | None = Field(None, max_length=60, pattern=CLE, description="Coffret remplacé")
    nom: str = Field(min_length=2, max_length=80)
    texte: str = Field(min_length=2, max_length=200)
    teinte: Teinte = "peche"
    articles: list[str] = Field(min_length=2, max_length=6, description="Slugs des articles")
    position: int = Field(0, ge=0, le=1000)
    est_visible: bool = True


class CoffretVue(EcrireCoffret):
    model_config = ConfigDict(from_attributes=True)

    id: UUID


class Coffrets(BaseModel):
    coffrets: list[CoffretVue]
    masques: list[str] = Field(description="Clés des coffrets du site que l'équipe a cachés")


def _tracer(session: AsyncSession, action: str, principal: Principal, objet: object) -> None:
    journaliser(
        session,
        JournalAudit,
        action=action,
        acteur_id=principal.id,
        objet_type=action.split(".")[0],
        objet_id=objet,
    )


async def _questions(session: AsyncSession) -> list[QuestionBoutique]:
    return list(
        await session.scalars(
            select(QuestionBoutique).order_by(QuestionBoutique.position, QuestionBoutique.cree_le)
        )
    )


async def _coffrets(session: AsyncSession) -> list[CoffretBoutique]:
    return list(
        await session.scalars(
            select(CoffretBoutique).order_by(CoffretBoutique.position, CoffretBoutique.cree_le)
        )
    )


@routeur.get("/questions", summary="Questions fréquentes écrites par l'équipe")
async def questions(session: AsyncSession = Depends(session_db)) -> Questions:
    toutes = await _questions(session)
    return Questions(
        questions=[QuestionVue.model_validate(q) for q in toutes if q.est_visible],
        masquees=[q.cle for q in toutes if q.cle and not q.est_visible],
    )


@routeur.get("/coffrets", summary="Coffrets à offrir composés par l'équipe")
async def coffrets(session: AsyncSession = Depends(session_db)) -> Coffrets:
    tous = await _coffrets(session)
    return Coffrets(
        coffrets=[CoffretVue.model_validate(c) for c in tous if c.est_visible],
        masques=[c.cle for c in tous if c.cle and not c.est_visible],
    )


@routeur.get("/admin/questions", summary="Toutes les questions de l'équipe, cachées comprises")
async def lister_questions(
    _: Principal = Depends(equipe), session: AsyncSession = Depends(session_db)
) -> list[QuestionVue]:
    return [QuestionVue.model_validate(q) for q in await _questions(session)]


@routeur.post(
    "/admin/questions", status_code=status.HTTP_201_CREATED, summary="Écrire une question"
)
async def creer_question(
    donnees: EcrireQuestion,
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> QuestionVue:
    question = QuestionBoutique(**donnees.model_dump())
    session.add(question)
    await _valider(session, "Cette question du site est déjà modifiée : corrigez-la")
    _tracer(session, "question.creee", principal, question.id)
    await session.commit()
    return QuestionVue.model_validate(question)


@routeur.put("/admin/questions/{question_id}", summary="Corriger une question")
async def modifier_question(
    question_id: UUID,
    donnees: EcrireQuestion,
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> QuestionVue:
    question = await session.get(QuestionBoutique, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question introuvable")
    for champ, valeur in donnees.model_dump(exclude={"cle"}).items():
        setattr(question, champ, valeur)
    _tracer(session, "question.modifiee", principal, question.id)
    await session.commit()
    return QuestionVue.model_validate(donnees.model_dump() | {"id": question_id})


@routeur.delete(
    "/admin/questions/{question_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer une question (celle du site revient, s'il y en a une)",
)
async def retirer_question(
    question_id: UUID,
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> None:
    question = await session.get(QuestionBoutique, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question introuvable")
    await session.delete(question)
    _tracer(session, "question.retiree", principal, question_id)
    await session.commit()


async def _valider(session: AsyncSession, message: str) -> None:
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(_409, message) from exc


async def _verifier_articles(session: AsyncSession, articles: list[str]) -> None:
    connus = set(
        await session.scalars(
            select(Produit.slug).where(
                Produit.slug.in_(articles),
                Produit.est_actif,
                Produit.categorie_reglementaire == CATEGORIE_LIBRE,
            )
        )
    )
    inconnus = [slug for slug in articles if slug not in connus]
    if inconnus or len(set(articles)) != len(articles):
        raise HTTPException(
            _422,
            f"Article absent de la boutique : {', '.join(inconnus)}"
            if inconnus
            else "Un article ne se met qu'une fois dans un coffret",
        )


@routeur.get("/admin/coffrets", summary="Tous les coffrets de l'équipe, cachés compris")
async def lister_coffrets(
    _: Principal = Depends(equipe), session: AsyncSession = Depends(session_db)
) -> list[CoffretVue]:
    return [CoffretVue.model_validate(c) for c in await _coffrets(session)]


@routeur.post("/admin/coffrets", status_code=status.HTTP_201_CREATED, summary="Composer un coffret")
async def creer_coffret(
    donnees: EcrireCoffret,
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> CoffretVue:
    if donnees.est_visible:  # cacher un coffret du site marche même si un article a disparu
        await _verifier_articles(session, donnees.articles)
    coffret = CoffretBoutique(**donnees.model_dump())
    session.add(coffret)
    await _valider(session, "Ce coffret du site est déjà modifié : corrigez-le")
    _tracer(session, "coffret.cree", principal, coffret.id)
    await session.commit()
    return CoffretVue.model_validate(coffret)


@routeur.put("/admin/coffrets/{coffret_id}", summary="Corriger un coffret")
async def modifier_coffret(
    coffret_id: UUID,
    donnees: EcrireCoffret,
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> CoffretVue:
    coffret = await session.get(CoffretBoutique, coffret_id)
    if coffret is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Coffret introuvable")
    if donnees.est_visible:
        await _verifier_articles(session, donnees.articles)
    for champ, valeur in donnees.model_dump(exclude={"cle"}).items():
        setattr(coffret, champ, valeur)
    _tracer(session, "coffret.modifie", principal, coffret.id)
    await session.commit()
    return CoffretVue.model_validate(donnees.model_dump() | {"id": coffret_id})


@routeur.delete(
    "/admin/coffrets/{coffret_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Retirer un coffret (celui du site revient, s'il y en a un)",
)
async def retirer_coffret(
    coffret_id: UUID,
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> None:
    coffret = await session.get(CoffretBoutique, coffret_id)
    if coffret is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Coffret introuvable")
    await session.delete(coffret)
    _tracer(session, "coffret.retire", principal, coffret_id)
    await session.commit()


def _dossier(request: Request) -> Path:
    parametres: ParametresBoutique = request.app.state.parametres
    return Path(parametres.dossier_medias)


@routeur.put("/admin/messages-vocaux/{place}", summary="Envoyer un message vocal")
async def envoyer_message_vocal(
    place: Place,
    request: Request,
    fichier: UploadFile = File(...),
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> dict[Place, str]:
    contenu = await fichier.read(messages_vocaux.POIDS_MAX + 1)
    if len(contenu) > messages_vocaux.POIDS_MAX:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, "Enregistrement trop lourd : 3 Mo au plus"
        )
    try:
        ancien = await messages_vocaux.enregistrer(session, place, contenu, _dossier(request))
    except messages_vocaux.SonRefuse as exc:
        raise HTTPException(_422, str(exc)) from exc
    _tracer(session, "message_vocal.envoye", principal, place.value)
    await session.commit()
    messages_vocaux.effacer(_dossier(request), ancien)
    return await messages_vocaux.lire(session)


@routeur.delete("/admin/messages-vocaux/{place}", summary="Retirer un message vocal")
async def retirer_message_vocal(
    place: Place,
    request: Request,
    principal: Principal = Depends(equipe),
    session: AsyncSession = Depends(session_db),
) -> dict[Place, str]:
    ancien = await messages_vocaux.retirer(session, place)
    _tracer(session, "message_vocal.retire", principal, place.value)
    await session.commit()
    messages_vocaux.effacer(_dossier(request), ancien)
    return await messages_vocaux.lire(session)
