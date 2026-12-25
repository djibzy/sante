"""Le tableau de bord de l'équipe, et la réserve de questions déjà relues."""

from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import ColumnElement, Integer, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, contains_eager

from formation import activite, passage
from formation.models import (
    Activite,
    DeclarationPaiement,
    Inscription,
    Promotion,
    Question,
    Reponse,
    Serie,
    StatutDeclaration,
    StatutInscription,
    StatutSerie,
    Tentative,
)
from formation.routes import EQUIPE, GESTION
from formation.schemas import (
    PromotionVue,
    QuestionDifficile,
    QuestionEquipe,
    QuestionReserve,
    SuiviPromotion,
    TableauDeBord,
)
from socle.db import session_db
from socle.security import Principal

routeur = APIRouter(prefix="/api/v1/equipe", tags=["pilotage"])
SEMAINE = timedelta(days=7)
REPONSES_MIN = 5  # en dessous, un pourcentage ne veut rien dire
DIFFICILE = 50
RESERVE_MAX = 60
ACCENTS = "àâäáãéèêëíìîïóòôöõúùûüçñ"
SANS_ACCENT = "aaaaaeeeeiiiiooooouuuucn"


def _reussite() -> ColumnElement[int]:
    return cast(func.round(100.0 * func.count().filter(Reponse.correcte) / func.count()), Integer)


@routeur.get("/tableau", summary="Qui travaille, et ce qui bloque")
async def tableau(
    _: Principal = Depends(GESTION), session: AsyncSession = Depends(session_db)
) -> TableauDeBord:
    instant = passage.maintenant()
    lundi = activite.lundi(instant)
    acceptee = Inscription.statut == StatutInscription.ACCEPTEE
    effectifs = {
        p: (total, actifs)
        for p, total, actifs in (
            await session.execute(
                select(
                    Inscription.promotion_id,
                    func.count(),
                    func.count().filter(Inscription.active_le > instant - SEMAINE),
                )
                .where(acceptee)
                .group_by(Inscription.promotion_id)
            )
        ).all()
    }
    # La troisième semaine de chacun se compte à partir de sa première réponse ; on attend qu'elle
    # soit finie pour en parler.
    debut = func.min(Activite.semaine)
    premieres = (
        select(Activite.inscription_id, debut.label("debut"))
        .group_by(Activite.inscription_id)
        .having(debut <= lundi - 3 * SEMAINE)
        .subquery()
    )
    troisieme = aliased(Activite)
    retours = {
        p: (concernes, revenus)
        for p, concernes, revenus in (
            await session.execute(
                select(Inscription.promotion_id, func.count(), func.count(troisieme.inscription_id))
                .join(premieres, premieres.c.inscription_id == Inscription.id)
                .outerjoin(
                    troisieme,
                    (troisieme.inscription_id == Inscription.id)
                    & (troisieme.semaine == premieres.c.debut + 14),
                )
                .where(acceptee)
                .group_by(Inscription.promotion_id)
            )
        ).all()
    }
    promotions = await session.scalars(
        select(Promotion).where(Promotion.archivee_le.is_(None)).order_by(Promotion.cree_le.desc())
    )
    difficiles = await session.execute(
        select(
            Question.id, Question.enonce, Serie.titre, Serie.promotion_id, func.count(), _reussite()
        )
        .join(Reponse, Reponse.question_id == Question.id)
        .join(Tentative, Tentative.id == Reponse.tentative_id)
        .join(Serie, Serie.id == Question.serie_id)
        .join(Promotion, Promotion.id == Serie.promotion_id)
        .where(
            Question.retiree_le.is_(None),
            Tentative.terminee_le.is_not(None),
            Promotion.archivee_le.is_(None),
        )
        .group_by(Question.id, Serie.id)
        .having(func.count() >= REPONSES_MIN, _reussite() < DIFFICILE)
        .order_by(_reussite(), func.count().desc(), Question.id)
        .limit(10)
    )
    return TableauDeBord(
        promotions=[
            SuiviPromotion(
                promotion=PromotionVue.model_validate(p),
                acceptes=effectifs.get(p.id, (0, 0))[0],
                actifs=effectifs.get(p.id, (0, 0))[1],
                concernes=retours.get(p.id, (0, 0))[0],
                troisieme_semaine=retours.get(p.id, (0, 0))[1],
            )
            for p in promotions
        ],
        questions_difficiles=[
            QuestionDifficile(
                question_id=q, enonce=enonce, serie=titre, promotion_id=p, reponses=n, reussite=taux
            )
            for q, enonce, titre, p, n, taux in difficiles.all()
        ],
        demandes=await session.scalar(
            select(func.count())
            .select_from(Inscription)
            .where(Inscription.statut == StatutInscription.EN_ATTENTE)
        )
        or 0,
        declarations=await session.scalar(
            select(func.count())
            .select_from(DeclarationPaiement)
            .where(DeclarationPaiement.statut == StatutDeclaration.EN_ATTENTE)
        )
        or 0,
        a_relire=await session.scalar(
            select(func.count(Serie.id.distinct()))
            .join(Question, Question.serie_id == Serie.id)
            .where(Serie.statut == StatutSerie.BROUILLON)
        )
        or 0,
    )


def _simple(texte: ColumnElement[str]) -> ColumnElement[str]:
    """« Hépatite » se trouve aussi en tapant « hepatite »."""
    return func.translate(func.lower(texte), ACCENTS, SANS_ACCENT)


@routeur.get("/themes", summary="Les thèmes déjà donnés à des questions")
async def themes(
    _: Principal = Depends(EQUIPE), session: AsyncSession = Depends(session_db)
) -> list[str]:
    lignes = await session.scalars(
        select(Question.theme).where(Question.theme != "").distinct().order_by(Question.theme)
    )
    return list(lignes)


@routeur.get("/questions", summary="Chercher dans les questions déjà relues")
async def reserve(
    recherche: str = "",
    _: Principal = Depends(EQUIPE),
    session: AsyncSession = Depends(session_db),
) -> list[QuestionReserve]:
    """Tous les mots cherchés, dans le thème, l'énoncé ou le cas. Reprise dans un exercice, une
    question repasse par la relecture."""
    texte = func.concat_ws(" ", Question.theme, Question.enonce, Question.cas)
    mots = [
        _simple(texte).contains(
            mot.lower().translate(str.maketrans(ACCENTS, SANS_ACCENT)), autoescape=True
        )
        for mot in recherche[:200].split()
    ]
    trouvees = await session.scalars(
        select(Question)
        .join(Serie, Serie.id == Question.serie_id)
        .where(
            Serie.statut.in_([StatutSerie.RELUE, StatutSerie.PUBLIEE]),
            Question.retiree_le.is_(None),
            *mots,
        )
        .order_by(Question.id.desc())
        .limit(RESERVE_MAX * 3)
    )
    # Une série copiée d'une promotion à l'autre ne montre pas deux fois la même question.
    uniques: dict[str, Question] = {}
    for question in trouvees:
        uniques.setdefault(question.enonce.casefold(), question)
    retenues = list(uniques.values())[:RESERVE_MAX]
    identifiants = [q.id for q in retenues]
    scores = {
        q: (n, taux)
        for q, n, taux in (
            await session.execute(
                select(Reponse.question_id, func.count(), _reussite())
                .where(Reponse.question_id.in_(identifiants), Reponse.repondue_le.is_not(None))
                .group_by(Reponse.question_id)
            )
        ).all()
    }
    series: dict[UUID, Serie] = {
        s.id: s
        for s in await session.scalars(
            select(Serie)
            .join(Serie.promotion)
            .options(contains_eager(Serie.promotion))
            .where(Serie.id.in_([q.serie_id for q in retenues]))
        )
    }
    return [
        QuestionReserve(
            **QuestionEquipe.model_validate(q).model_dump(),
            serie=series[q.serie_id].titre,
            promotion=PromotionVue.model_validate(series[q.serie_id].promotion),
            reponses=scores.get(q.id, (0, None))[0],
            reussite=scores.get(q.id, (0, None))[1],
        )
        for q in retenues
    ]
