"""Point d'entrée : uvicorn annuaire.main:creer_app --factory"""

import logging

from fastapi import FastAPI

from annuaire import accords
from annuaire.config import ParametresAnnuaire
from annuaire.routes import equipe, frequentation, imports, interne, membres, public, reglages
from annuaire.simulation import EXEMPLES
from socle.application import creer_application
from socle.simulation import avec_simulation


def sans_recherche(ligne: logging.LogRecord) -> bool:
    """Coupe l'adresse au « ? » dans le journal d'accès d'uvicorn : ce qu'une personne cherche
    (un service, un quartier) n'est gardé nulle part."""
    if isinstance(ligne.args, tuple) and len(ligne.args) == 5:
        client, methode, chemin, version, statut = ligne.args
        ligne.args = (client, methode, str(chemin).partition("?")[0], version, statut)
    return True


def creer_app(parametres: ParametresAnnuaire | None = None) -> FastAPI:
    return avec_simulation(_creer(parametres or ParametresAnnuaire()), _creer, EXEMPLES)


def _creer(parametres: ParametresAnnuaire) -> FastAPI:
    logging.getLogger("uvicorn.access").addFilter(sans_recherche)
    return creer_application(
        service="annuaire",
        titre="Annuaire : centres de santé vérifiés, recherche publique",
        parametres=parametres,
        routeurs=[
            public.routeur,
            frequentation.routeur,
            equipe.routeur,
            accords.routeur,
            imports.routeur,
            reglages.routeur,
            membres.routeur,
            interne.routeur,
        ],
    )
