"""Point d'entrée : uvicorn formation.main:creer_app --factory"""

from fastapi import FastAPI

from formation import accords
from formation.config import ParametresFormation
from formation.routes import (
    communaute,
    ecole,
    equipe,
    etudiant,
    exposes,
    fiches,
    interne,
    medias,
    membres,
    packs,
    paiements,
    pilotage,
    progression,
    propositions,
    quiz,
    reglages,
    revision,
    series,
    staffs,
)
from formation.simulation import EXEMPLES
from socle.application import creer_application
from socle.simulation import avec_simulation


def creer_app(parametres: ParametresFormation | None = None) -> FastAPI:
    return avec_simulation(_creer(parametres or ParametresFormation()), _creer, EXEMPLES)


def _creer(parametres: ParametresFormation) -> FastAPI:
    return creer_application(
        service="formation",
        titre="Formation : espace des étudiants en santé",
        parametres=parametres,
        routeurs=[
            etudiant.routeur,
            quiz.routeur,
            revision.routeur,
            packs.routeur,
            ecole.routeur,
            exposes.routeur,
            propositions.routeur,
            progression.routeur,
            equipe.routeur,
            series.routeur,
            membres.routeur,
            paiements.routeur,
            ecole.routeur_equipe,
            staffs.routeur,
            communaute.routeur,
            fiches.routeur,
            medias.routeur,
            pilotage.routeur,
            accords.routeur,
            reglages.routeur,
            interne.routeur,
        ],
    )
