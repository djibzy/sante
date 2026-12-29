"""Point d'entrée : uvicorn professionnels.main:creer_app --factory"""

from fastapi import FastAPI

from professionnels import accords
from professionnels.anonymat import Sceau
from professionnels.coffre import Coffre, lire_cle
from professionnels.config import ParametresProfessionnels
from professionnels.routes import (
    annonces,
    canal,
    catalogue,
    employeurs,
    equipe,
    groupes,
    identifiants,
    membre,
    membres,
    tableau,
)
from professionnels.simulation import EXEMPLES
from socle.application import creer_application
from socle.simulation import avec_simulation


def creer_app(parametres: ParametresProfessionnels | None = None) -> FastAPI:
    return avec_simulation(_creer(parametres or ParametresProfessionnels()), _creer, EXEMPLES)


def _creer(parametres: ParametresProfessionnels) -> FastAPI:
    # Lue au démarrage : sans clé en production, le service refuse de partir.
    cle = lire_cle(parametres.cle_diplomes.get_secret_value(), parametres.environnement)
    app = creer_application(
        service="professionnels",
        titre="Professionnels : espace privé des professionnels de santé vérifiés",
        parametres=parametres,
        routeurs=[
            membre.routeur,
            identifiants.routeur,
            annonces.routeur,
            employeurs.routeur,
            catalogue.routeur,
            canal.routeur,
            groupes.routeur,
            equipe.routeur,
            tableau.routeur,
            accords.routeur,
            membres.routeur,
        ],
    )
    app.state.coffre = Coffre(cle)
    app.state.sceau = Sceau(cle)
    return app
