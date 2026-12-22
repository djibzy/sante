"""L'examen blanc : une copie entière et une seule durée. L'étudiant va d'une question à l'autre,
change d'avis, puis rend sa copie ; à l'heure dite, elle est rendue pour lui.

Chaque réponse est enregistrée aussitôt : un téléphone éteint ne perd rien. Comme pour le quiz, le
serveur tient l'heure et tout se fait sous le verrou de la tentative.
"""

from datetime import datetime
from uuid import UUID

from fastapi import HTTPException, status

from formation import passage
from formation.models import Reponse, Serie, Tentative
from formation.schemas import CopieExamen, QuestionExamen, SerieResume


def distribuer(essai: Tentative, instant: datetime) -> None:
    """Toutes les questions sont servies en même temps, au début."""
    essai.reponses = [
        Reponse(question_id=UUID(q), servie_le=instant, choix=[], correcte=False, hors_delai=False)
        for q in essai.ordre
    ]


def repondre(
    serie: Serie, essai: Tentative, question_id: UUID, choix: list[int], instant: datetime
) -> None:
    reponse = next((r for r in essai.reponses if r.question_id == question_id), None)
    if reponse is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cette question n'est pas dans l'examen")
    question = passage.la_question(serie, question_id)
    reponse.choix = passage.choix_valides(question, choix)
    reponse.correcte = reponse.choix == list(question.bonnes)
    reponse.repondue_le = instant if reponse.choix else None  # tout décocher : sans réponse


def vue(serie: Serie, essai: Tentative, instant: datetime) -> CopieExamen:
    terminee = essai.terminee_le is not None
    reponses = {str(r.question_id): r for r in essai.reponses}
    questions = {str(q.id): q for q in serie.questions}
    return CopieExamen(
        serie=SerieResume.model_validate(serie),
        total=len(essai.ordre),
        questions=[]
        if terminee
        else [
            QuestionExamen(
                id=questions[q].id,
                enonce=questions[q].enonce,
                choix=questions[q].choix,
                plusieurs=len(questions[q].bonnes) > 1,
                choisis=reponses[q].choix,
            )
            for q in essai.ordre
        ],
        secondes_restantes=0
        if terminee
        else max(0, (passage.limite_examen(serie, essai) - instant).total_seconds()),
        terminee=terminee,
        score=essai.score if terminee and passage.resultats_visibles(serie, instant) else None,
        se_refait=passage.se_refait(serie),
    )
