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

from formation.models import Question, Reponse, Serie, StatutFiche, Tentative, TypeSerie
from formation.schemas import (
    Avancement,
    Correction,
    CorrigeQuestion,
    FicheLien,
    QuestionPosee,
    QuestionServie,
    SerieResume,
)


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


def actives(serie: Serie) -> list[Question]:
    """Sans les questions retirées après la publication."""
    return [q for q in serie.questions if q.retiree_le is None]


def melanger(serie: Serie) -> list[str]:
    """Un ordre au hasard, où les étapes d'un cas pratique se suivent toujours."""
    blocs: list[list[Question]] = []
    for question in actives(serie):
        if question.cas and blocs and blocs[-1][-1].cas == question.cas:
            blocs[-1].append(question)
        else:
            blocs.append([question])
    random.SystemRandom().shuffle(blocs)
    return [str(q.id) for bloc in blocs for q in bloc]


def ecarter(serie: Serie, essai: Tentative) -> bool:
    """Ôte de la copie les questions retirées, et refait la note si elle était déjà donnée."""
    gardees = {str(q.id) for q in actives(serie)}
    ordre = [q for q in essai.ordre if q in gardees]
    if len(ordre) == len(essai.ordre):
        return False
    essai.ordre = ordre
    essai.reponses = [r for r in essai.reponses if str(r.question_id) in gardees]
    ancien, meilleur = essai.score, essai.meilleur_score
    if essai.terminee_le is not None:
        essai.score = sum(r.correcte for r in essai.reponses)
        if serie.type != TypeSerie.EXAMEN:
            essai.duree_ms = _duree(essai)
    if meilleur is not None:
        # Les réponses d'un ancien passage ne sont plus là : au doute, l'étudiant garde ses points.
        dernier = essai.terminee_le is not None and meilleur == ancien
        essai.meilleur_score = essai.score if dernier else min(meilleur, len(ordre))
    return True


def nouvelle(serie: Serie, inscription_id: UUID, instant: datetime) -> Tentative:
    ordre = melanger(serie)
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


def _duree(essai: Tentative) -> int:
    return sum(
        int((r.repondue_le - r.servie_le).total_seconds() * 1000)
        for r in essai.reponses
        if r.repondue_le
    )


def clore(essai: Tentative, instant: datetime) -> None:
    essai.terminee_le = instant
    essai.score = sum(r.correcte for r in essai.reponses)
    essai.meilleur_score = max(essai.meilleur_score or 0, essai.score)
    essai.duree_ms = _duree(essai)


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
    ecarter(serie, essai)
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


def absente(serie: Serie, question_id: UUID, sinon: str) -> HTTPException:
    """La question ne se pose pas (ou plus) : l'écran reconnaît celle qui vient d'être retirée."""
    retiree = any(q.id == question_id and q.retiree_le for q in serie.questions)
    return HTTPException(
        status.HTTP_409_CONFLICT,
        "Cette question vient d'être retirée : passez à la suite" if retiree else sinon,
    )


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
        raise absente(serie, question_id, "Cette question n'est pas celle en cours")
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


def posee(question: Question) -> QuestionPosee:
    return QuestionPosee(
        id=question.id,
        enonce=question.enonce,
        choix=question.choix,
        plusieurs=len(question.bonnes) > 1,
        cas=question.cas,
        image_id=question.image_id,
        image_description=question.image_description,
    )


def corrige(question: Question) -> CorrigeQuestion:
    """La question et sa réponse ; il faut avoir chargé sa fiche de cours."""
    fiche = question.fiche
    return CorrigeQuestion(
        question_id=question.id,
        enonce=question.enonce,
        choix=question.choix,
        bonnes=question.bonnes,
        explication=question.explication,
        cas=question.cas,
        image_id=question.image_id,
        image_description=question.image_description,
        audio_id=question.audio_id,
        audio_bambara_id=question.audio_bambara_id,
        fiche=FicheLien.model_validate(fiche)
        if fiche is not None and fiche.statut == StatutFiche.PUBLIEE
        else None,
    )


def correction(serie: Serie, reponse: Reponse) -> Correction:
    return Correction(
        **corrige(la_question(serie, reponse.question_id)).model_dump(),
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
        limite = _limite(serie, en_cours)
        servie = QuestionServie(
            **posee(la_question(serie, en_cours.question_id)).model_dump(),
            rang=len(essai.reponses),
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
