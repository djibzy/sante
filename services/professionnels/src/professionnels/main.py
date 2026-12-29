"""Point d'entrée : uvicorn professionnels.main:creer_app --factory"""

from fastapi import FastAPI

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
from socle.application import creer_application


def creer_app(parametres: ParametresProfessionnels | None = None) -> FastAPI:
    p = parametres or ParametresProfessionnels()
    # Lue au démarrage : sans clé en production, le service refuse de partir.
    cle = lire_cle(p.cle_diplomes.get_secret_value(), p.environnement)
    app = creer_application(
        service="professionnels",
        titre="Professionnels : espace privé des professionnels de santé vérifiés",
        parametres=p,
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
            membres.routeur,
        ],
    )
    app.state.coffre = Coffre(cle)
    app.state.sceau = Sceau(cle)
    return app
