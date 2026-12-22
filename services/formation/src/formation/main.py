"""Point d'entrée : uvicorn formation.main:creer_app --factory"""

from fastapi import FastAPI

from formation.config import ParametresFormation
from formation.routes import (
    equipe,
    etudiant,
    exposes,
    membres,
    progression,
    propositions,
    quiz,
    series,
)
from socle.application import creer_application


def creer_app(parametres: ParametresFormation | None = None) -> FastAPI:
    return creer_application(
        service="formation",
        titre="Formation : espace des étudiants en santé",
        parametres=parametres or ParametresFormation(),
        routeurs=[
            etudiant.routeur,
            quiz.routeur,
            exposes.routeur,
            propositions.routeur,
            progression.routeur,
            equipe.routeur,
            series.routeur,
            membres.routeur,
        ],
    )
