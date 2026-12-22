"""Le passage d'une série : quelle question servir, combien de temps il reste, juste ou faux.

Le serveur tient l'heure. Une question est « servie » une seule fois ; le temps court à partir de
là, que la page soit rechargée, fermée ou ouverte sur un autre téléphone. Tout se fait sous le
verrou de la tentative : deux envois simultanés passent l'un après l'autre.
"""

import random
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from formation.models import Question, Reponse, Serie, Tentative, TypeSerie
from formation.schemas import Avancement, Correction, QuestionServie, SerieResume


def maintenant() -> datetime:
    """Heure du serveur (remplacée en test)."""
    return datetime.now(UTC)


def est_fermee(serie: Serie, instant: datetime) -> bool:
    return serie.ferme_le is not None and instant >= serie.ferme_le


def resultats_visibles(serie: Serie, instant: datetime) -> bool:
    """Un quiz, ou un examen à date commune, ne se corrige qu'une fois fermé pour tous : sinon le
    premier donne les réponses."""
    return se_refait(serie) or est_fermee(serie, instant)


def se_refait(serie: Serie) -> bool:
    """Un exercice, ou un examen blanc que chacun passe quand il veut. Un quiz, ou un examen à
    date commune, ne se passe qu'une fois."""
    return serie.type == TypeSerie.EXERCICE or (
        serie.type == TypeSerie.EXAMEN and serie.ferme_le is None
    )


async def tentative(
    session: AsyncSession, serie_id: UUID, inscription_id: UUID, *, verrou: bool = True
) -> Tentative | None:
    requete = (
        select(Tentative)
        .options(selectinload(Tentative.reponses))
        .where(Tentative.serie_id == serie_id, Tentative.inscription_id == inscription_id)
        .execution_options(populate_existing=True)
    )
    if verrou:
        requete = requete.with_for_update(of=Tentative)
    trouvee: Tentative | None = await session.scalar(requete)
    return trouvee


def nouvelle(serie: Serie, inscription_id: UUID, instant: datetime) -> Tentative:
    ordre = [str(q.id) for q in serie.questions]
    random.SystemRandom().shuffle(ordre)
    return Tentative(
        serie_id=serie.id,
        inscription_id=inscription_id,
        ordre=ordre,
        commencee_le=instant,
        reponses=[],
    )


def _limite(serie: Serie, reponse: Reponse) -> datetime | None:
    if serie.secondes_par_question is None:
        return None
    limite = reponse.servie_le + timedelta(seconds=serie.secondes_par_question)
    return min(limite, serie.ferme_le) if serie.ferme_le else limite


def clore(essai: Tentative, instant: datetime) -> None:
    essai.terminee_le = instant
    essai.score = sum(r.correcte for r in essai.reponses)
    essai.meilleur_score = max(essai.meilleur_score or 0, essai.score)
    essai.duree_ms = sum(
        int((r.repondue_le - r.servie_le).total_seconds() * 1000)
        for r in essai.reponses
        if r.repondue_le
    )


def limite_examen(serie: Serie, essai: Tentative) -> datetime:
    fin = essai.commencee_le + timedelta(minutes=serie.duree_minutes or 0)
    return min(fin, serie.ferme_le) if serie.ferme_le else fin


def rendre(essai: Tentative, instant: datetime) -> None:
    """La copie entière d'un examen : sa durée court du début à la remise."""
    clore(essai, instant)
    essai.duree_ms = int((instant - essai.commencee_le).total_seconds() * 1000)


def avancer(
    serie: Serie, essai: Tentative, instant: datetime, grace_secondes: int = 0
) -> Reponse | None:
    """La réponse en attente (question servie, temps non écoulé), ou rien si c'est fini. Un examen
    blanc n'a pas de question en attente : sa copie est seulement rendue à l'heure dite."""
    if essai.terminee_le:
        return None
    if serie.type == TypeSerie.EXAMEN:
        fin = limite_examen(serie, essai)
        if instant >= fin + timedelta(seconds=grace_secondes):
            rendre(essai, fin)
        return None
    en_attente = next((r for r in essai.reponses if r.repondue_le is None), None)
    if en_attente is not None:
        limite = _limite(serie, en_attente)
        if limite is None or instant < limite:
            return en_attente
        en_attente.repondue_le = limite
        en_attente.hors_delai = True
    faites = {str(r.question_id) for r in essai.reponses}
    suivante = next((q for q in essai.ordre if q not in faites), None)
    if suivante is None or est_fermee(serie, instant):
        clore(essai, instant)
        return None
    servie = Reponse(
        tentative_id=essai.id,
        question_id=UUID(suivante),
        servie_le=instant,
        choix=[],
        correcte=False,
        hors_delai=False,
    )
    essai.reponses.append(servie)
    return servie


def repondre(
    serie: Serie,
    essai: Tentative,
    question_id: UUID,
    choix: list[int],
    instant: datetime,
    grace_secondes: int,
) -> Reponse:
    reponse = next((r for r in essai.reponses if r.question_id == question_id), None)
    if reponse is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette question n'est pas celle en cours")
    if reponse.repondue_le is not None:
        return reponse  # envoi répété sur un réseau lent : la première réponse reste
    question = la_question(serie, question_id)
    choisis = choix_valides(question, choix)
    limite = _limite(serie, reponse)
    if limite is not None and instant > limite + timedelta(seconds=grace_secondes):
        reponse.repondue_le = limite
        reponse.hors_delai = True
        return reponse
    reponse.repondue_le = min(instant, limite) if limite else instant
    reponse.choix = choisis
    reponse.correcte = choisis == list(question.bonnes)
    return reponse


def la_question(serie: Serie, identifiant: UUID) -> Question:
    return next(q for q in serie.questions if q.id == identifiant)


def choix_valides(question: Question, choix: list[int]) -> list[int]:
    choisis = sorted(set(choix))
    if choisis and (choisis[0] < 0 or choisis[-1] >= len(question.choix)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Ce choix n'existe pas")
    return choisis


def correction(serie: Serie, reponse: Reponse) -> Correction:
    question = la_question(serie, reponse.question_id)
    return Correction(
        question_id=question.id,
        enonce=question.enonce,
        choix=question.choix,
        bonnes=question.bonnes,
        explication=question.explication,
        votre_choix=reponse.choix,
        correcte=reponse.correcte,
        hors_delai=reponse.hors_delai,
    )


def vue(
    serie: Serie,
    essai: Tentative,
    en_cours: Reponse | None,
    instant: datetime,
    corrigee: Reponse | None = None,
) -> Avancement:
    servie = None
    if en_cours is not None:
        question = la_question(serie, en_cours.question_id)
        limite = _limite(serie, en_cours)
        servie = QuestionServie(
            id=question.id,
            rang=len(essai.reponses),
            enonce=question.enonce,
            choix=question.choix,
            plusieurs=len(question.bonnes) > 1,
            secondes_restantes=(limite - instant).total_seconds() if limite else None,
        )
    visible = resultats_visibles(serie, instant)
    return Avancement(
        serie=SerieResume.model_validate(serie),
        total=len(essai.ordre),
        faites=sum(r.repondue_le is not None for r in essai.reponses),
        question=servie,
        terminee=essai.terminee_le is not None,
        score=essai.score if essai.terminee_le and visible else None,
        correction=correction(serie, corrigee)
        if corrigee is not None and serie.type == TypeSerie.EXERCICE
        else None,
    )
