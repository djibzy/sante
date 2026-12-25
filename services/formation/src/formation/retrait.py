"""Une question publiée se révèle fausse : elle sort de la série. Elle ne se pose plus, et chaque
copie déjà commencée ou rendue est refaite sans elle. La fiche reste en base, avec son motif."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation import passage
from formation.models import Inscription, Question, Serie, StatutInscription, Tentative, TypeSerie
from formation.schemas import QuestionSerie, SaisieSerie


async def refaire_les_notes(session: AsyncSession, serie: Serie) -> tuple[int, list[UUID]]:
    """Combien de copies ont changé, et les comptes à prévenir."""
    copies = await session.scalars(
        select(Tentative)
        .options(selectinload(Tentative.reponses))
        .where(Tentative.serie_id == serie.id)
        .order_by(Tentative.id)
        .with_for_update(of=Tentative)
        .execution_options(populate_existing=True)
    )
    touchees = [essai for essai in copies.all() if passage.ecarter(serie, essai)]
    comptes = await session.scalars(
        select(Inscription.compte_id).where(
            Inscription.id.in_([essai.inscription_id for essai in touchees]),
            Inscription.statut != StatutInscription.REFUSEE,
        )
    )
    return len(touchees), list(comptes)


def saisie_de(serie: Serie, promotion_id: UUID) -> SaisieSerie:
    """La série telle qu'on la reprendrait ailleurs : sans ses questions retirées, et sans les
    fiches de cours d'une autre promotion."""
    questions = [
        QuestionSerie.model_validate(q, from_attributes=True) for q in passage.actives(serie)
    ]
    if promotion_id != serie.promotion_id:
        for question in questions:
            question.fiche_id = None
    champs = {c: getattr(serie, c) for c in SaisieSerie.model_fields if c != "questions"}
    return SaisieSerie(**champs, questions=questions)


def saisie_corrigee(serie: Serie, question: Question) -> SaisieSerie:
    """Un exercice d'une question, à corriger : l'erreur est encore dedans, l'équipe la reprend."""
    return SaisieSerie(
        type=TypeSerie.EXERCICE,
        titre=f"Question corrigée : {serie.titre}"[:160],
        ouvre_le=passage.maintenant(),
        questions=[QuestionSerie.model_validate(question, from_attributes=True)],
    )
