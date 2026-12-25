"""Où en est chaque étudiant : exercices, quiz fermés, exposés, questions retenues."""

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from formation import acces, passage
from formation.models import (
    Expose,
    Orateur,
    Presence,
    Proposition,
    Question,
    ReponseStaff,
    Serie,
    Staff,
    StatutProposition,
    StatutSerie,
    StatutStaff,
    Tentative,
    TypeSerie,
)
from formation.schemas import Progression


async def clore_les_oubliees(session: AsyncSession, promotion_id: UUID, instant: datetime) -> None:
    """Quiz fermés et examens dont le temps est passé, laissés en route : ils se terminent avec ce
    qui a été répondu."""
    lignes = await session.execute(
        select(Tentative.serie_id, Tentative.inscription_id)
        .join(Serie, Serie.id == Tentative.serie_id)
        .where(
            Serie.promotion_id == promotion_id,
            (Serie.ferme_le <= instant)
            | (Tentative.commencee_le + Serie.duree_minutes * timedelta(minutes=1) <= instant),
            Tentative.terminee_le.is_(None),
        )
        .order_by(Tentative.id)
    )
    for serie_id, inscription_id in lignes.all():
        serie = await acces.serie(session, serie_id)
        essai = await passage.tentative(session, serie_id, inscription_id)
        if essai is not None:
            passage.avancer(serie, essai, instant)
    await session.commit()


def _sur_vingt(obtenus: int, possibles: int) -> float | None:
    return round(20 * obtenus / possibles, 1) if possibles else None


async def progressions(
    session: AsyncSession, promotion_id: UUID, inscriptions: list[UUID], instant: datetime
) -> dict[UUID, Progression]:
    """La progression de ces étudiants. Un quiz encore ouvert n'y paraît pas : sa note non plus."""
    await clore_les_oubliees(session, promotion_id, instant)
    nombre = (
        select(func.count())
        .where(Question.serie_id == Serie.id, Question.retiree_le.is_(None))
        .correlate(Serie)
        .scalar_subquery()
    )
    series = {
        identifiant: (genre, questions)
        for identifiant, genre, questions in (
            await session.execute(
                select(Serie.id, Serie.type, nombre).where(
                    Serie.promotion_id == promotion_id,
                    Serie.statut == StatutSerie.PUBLIEE,
                    Serie.ouvre_le <= instant,
                    nombre > 0,
                    (Serie.type == TypeSerie.EXERCICE)
                    | (Serie.ferme_le <= instant)
                    | ((Serie.type == TypeSerie.EXAMEN) & Serie.ferme_le.is_(None)),
                )
            )
        ).all()
    }
    faits: dict[UUID, dict[str, int]] = {i: {} for i in inscriptions}
    # Par genre noté : points obtenus, points possibles.
    points = {i: {TypeSerie.QUIZ: [0, 0], TypeSerie.EXAMEN: [0, 0]} for i in inscriptions}
    for serie_id, inscription_id, meilleur in (
        await session.execute(
            select(
                Tentative.serie_id,
                Tentative.inscription_id,
                func.coalesce(Tentative.meilleur_score, Tentative.score),
            ).where(
                Tentative.inscription_id.in_(inscriptions),
                Tentative.terminee_le.is_not(None) | Tentative.deja_terminee,
            )
        )
    ).all():
        if serie_id not in series:
            continue
        genre, questions = series[serie_id]
        faits[inscription_id][genre] = faits[inscription_id].get(genre, 0) + 1
        if genre in points[inscription_id]:
            points[inscription_id][TypeSerie(genre)][0] += meilleur
            points[inscription_id][TypeSerie(genre)][1] += questions
    exposes = {
        i: (n, moyenne)
        for i, n, moyenne in (
            await session.execute(
                select(
                    Orateur.inscription_id,
                    func.count(),
                    func.avg(func.coalesce(Orateur.note, Expose.note)),
                )
                .join(Expose, Expose.id == Orateur.expose_id)
                .where(Orateur.inscription_id.in_(inscriptions), Expose.prevu_le <= instant)
                .group_by(Orateur.inscription_id)
            )
        ).all()
    }
    retenues = {
        i: n
        for i, n in (
            await session.execute(
                select(Proposition.inscription_id, func.count())
                .where(
                    Proposition.inscription_id.in_(inscriptions),
                    Proposition.statut == StatutProposition.RETENUE,
                )
                .group_by(Proposition.inscription_id)
            )
        ).all()
    }
    tenus = {
        i: len(questions)
        for i, questions in (
            await session.execute(
                select(Staff.id, Staff.questions).where(
                    Staff.promotion_id == promotion_id, Staff.statut == StatutStaff.TERMINE
                )
            )
        ).all()
    }
    suivis = {
        i: n
        for i, n in (
            await session.execute(
                select(Presence.inscription_id, func.count())
                .where(Presence.inscription_id.in_(inscriptions), Presence.staff_id.in_(tenus))
                .group_by(Presence.inscription_id)
            )
        ).all()
    }
    # Points obtenus et possibles, sur les exercices de staff où l'étudiant a répondu.
    copies: dict[UUID, list[int]] = {i: [0, 0] for i in inscriptions}
    for i, staff_id, bonnes in (
        await session.execute(
            select(
                ReponseStaff.inscription_id,
                ReponseStaff.staff_id,
                func.count().filter(ReponseStaff.correcte),
            )
            .where(ReponseStaff.inscription_id.in_(inscriptions), ReponseStaff.staff_id.in_(tenus))
            .group_by(ReponseStaff.inscription_id, ReponseStaff.staff_id)
        )
    ).all():
        copies[i][0] += bonnes
        copies[i][1] += tenus[staff_id]
    genres = [genre for genre, _ in series.values()]
    resultat = {}
    for i in inscriptions:
        presentes, moyenne = exposes.get(i, (0, None))
        resultat[i] = Progression(
            exercices_faits=faits[i].get(TypeSerie.EXERCICE, 0),
            exercices_total=genres.count(TypeSerie.EXERCICE),
            quiz_faits=faits[i].get(TypeSerie.QUIZ, 0),
            quiz_total=genres.count(TypeSerie.QUIZ),
            moyenne_quiz=_sur_vingt(*points[i][TypeSerie.QUIZ]),
            examens_faits=faits[i].get(TypeSerie.EXAMEN, 0),
            examens_total=genres.count(TypeSerie.EXAMEN),
            moyenne_examens=_sur_vingt(*points[i][TypeSerie.EXAMEN]),
            exposes_faits=presentes,
            moyenne_exposes=round(float(moyenne), 1) if moyenne is not None else None,
            questions_retenues=retenues.get(i, 0),
            staffs_suivis=suivis.get(i, 0),
            staffs_total=len(tenus),
            moyenne_staffs=_sur_vingt(*copies[i]),
        )
    return resultat
