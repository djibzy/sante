"""La révision : les questions reviennent au bon moment.

Une question juste revient de plus en plus tard (1, 3, 7, 14 puis 30 jours) ; une question fausse
revient dix minutes après. D'abord celles qui sont dues, puis les nouvelles, en commençant par
celles ratées dans un exercice, un quiz ou un examen.

Une question n'entre en révision que si sa correction est déjà permise à cet étudiant : la révision
ne doit pas donner les réponses d'un quiz ouvert ou d'un examen blanc pas encore passé.
"""

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from formation.models import (
    Question,
    Reponse,
    Revision,
    Serie,
    StatutSerie,
    Tentative,
    TypeSerie,
)
from formation.schemas import EtatRevision, QuestionRevision

ERREUR = timedelta(minutes=10)
DELAIS = [timedelta(days=j) for j in (1, 3, 7, 14, 30)]  # après 1, 2, 3… bonnes réponses de suite
ACQUISE = 3


def permises(promotion_id: UUID, inscription_id: UUID, instant: datetime) -> ColumnElement[bool]:
    """Condition sur Serie (jointe à Question)."""
    en_cours = (
        select(Tentative.id)
        .where(
            Tentative.serie_id == Serie.id,
            Tentative.inscription_id == inscription_id,
            Tentative.terminee_le.is_(None),
        )
        .exists()
    )
    passe = (
        select(Tentative.id)
        .where(
            Tentative.serie_id == Serie.id,
            Tentative.inscription_id == inscription_id,
            Tentative.terminee_le.is_not(None),
        )
        .exists()
    )
    return (
        (Serie.promotion_id == promotion_id)
        & (Serie.statut == StatutSerie.PUBLIEE)
        & (Serie.ouvre_le <= instant)
        & (
            (Serie.type == TypeSerie.EXERCICE)
            | (Serie.ferme_le <= instant)
            | ((Serie.type == TypeSerie.EXAMEN) & Serie.ferme_le.is_(None) & passe & ~en_cours)
        )
    )


async def etat(
    session: AsyncSession, promotion_id: UUID, inscription_id: UUID, instant: datetime
) -> EtatRevision:
    ratee = (
        select(Reponse.id)
        .join(Tentative, Tentative.id == Reponse.tentative_id)
        .where(
            Tentative.inscription_id == inscription_id,
            Reponse.question_id == Question.id,
            Tentative.terminee_le.is_not(None),
            ~Reponse.correcte,
        )
        .exists()
    )
    base = (
        select(Question, Revision.revoir_le)
        .join(Serie, Serie.id == Question.serie_id)
        .outerjoin(
            Revision,
            (Revision.question_id == Question.id) & (Revision.inscription_id == inscription_id),
        )
        .where(permises(promotion_id, inscription_id, instant))
    )
    dues = Revision.revoir_le <= instant
    nouvelles = Revision.question_id.is_(None)
    nombres = (
        await session.execute(
            base.with_only_columns(
                func.count(),
                func.count().filter(dues),
                func.count().filter(nouvelles),
                func.count().filter(Revision.palier >= ACQUISE),
                func.min(Revision.revoir_le).filter(Revision.revoir_le > instant),
            )
        )
    ).one()
    total, a_revoir, inconnues, acquises, prochaine = nombres
    question = None
    if a_revoir:
        question = await session.scalar(
            base.where(dues).order_by(Revision.revoir_le, Question.id).limit(1)
        )
    elif inconnues:
        question = await session.scalar(
            base.where(nouvelles).order_by(ratee.desc(), func.random()).limit(1)
        )
    return EtatRevision(
        a_revoir=a_revoir,
        nouvelles=inconnues,
        acquises=acquises,
        total=total,
        prochaine_le=None if question else prochaine,
        question=QuestionRevision(
            id=question.id,
            enonce=question.enonce,
            choix=question.choix,
            plusieurs=len(question.bonnes) > 1,
        )
        if question
        else None,
    )


async def noter(
    session: AsyncSession, inscription_id: UUID, question_id: UUID, juste: bool, instant: datetime
) -> datetime:
    """Quand la question reviendra. À appeler sous le verrou de l'inscription : un envoi répété,
    avant l'heure, ne compte pas deux fois."""
    fiche = await session.get(Revision, (inscription_id, question_id))
    if fiche is None:
        fiche = Revision(
            inscription_id=inscription_id, question_id=question_id, palier=0, revoir_le=instant
        )
        session.add(fiche)
    if fiche.revoir_le <= instant:
        fiche.palier = fiche.palier + 1 if juste else 0
        delai = DELAIS[min(fiche.palier, len(DELAIS)) - 1] if juste else ERREUR
        fiche.revoir_le = instant + delai
    return fiche.revoir_le
