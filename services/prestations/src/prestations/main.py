"""Point d'entrée : uvicorn prestations.main:creer_app --factory"""

from fastapi import FastAPI

from prestations.config import ParametresPrestations
from prestations.routes import (
    collectes,
    contrats,
    demandes,
    factures,
    membres,
    messagerie,
    partenaires,
    public,
    reglages,
    releves,
    studio,
    suivi,
)
from prestations.simulation import EXEMPLES
from socle.application import creer_application
from socle.simulation import avec_simulation


def creer_app(parametres: ParametresPrestations | None = None) -> FastAPI:
    return avec_simulation(_creer(parametres or ParametresPrestations()), _creer, EXEMPLES)


def _creer(parametres: ParametresPrestations) -> FastAPI:
    return creer_application(
        service="prestations",
        titre="Prestations : services aux structures de santé",
        parametres=parametres,
        routeurs=[
            public.routeur,
            collectes.routeur,
            partenaires.routeur,
            demandes.routeur,
            contrats.routeur,
            releves.routeur,
            factures.routeur,
            messagerie.routeur,
            suivi.routeur,
            studio.routeur,
            reglages.routeur,
            membres.routeur,
        ],
    )
