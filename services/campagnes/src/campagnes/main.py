"""Point d'entrée : uvicorn campagnes.main:creer_app --factory"""

from fastapi import FastAPI

from campagnes.config import ParametresCampagnes
from campagnes.routes import (
    bilan,
    campagnes,
    coordination,
    espaces,
    habilitations,
    missions_digitales,
)
from socle.application import creer_application


def creer_app(parametres: ParametresCampagnes | None = None) -> FastAPI:
    return creer_application(
        service="campagnes",
        titre="Campagnes : préparer, coordonner et évaluer une campagne de sensibilisation",
        parametres=parametres or ParametresCampagnes(),
        routeurs=[
            habilitations.routeur,
            campagnes.routeur,
            coordination.routeur,
            missions_digitales.routeur,
            espaces.routeur,
            bilan.routeur,
        ],
    )
