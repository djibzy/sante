"""Point d'entrée : uvicorn marche.main:creer_app --factory"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from marche.config import ParametresMarche
from marche.routes import catalogue, commandes, equipe, moi, vendeur
from socle.application import creer_application


def creer_app(parametres: ParametresMarche | None = None) -> FastAPI:
    p = parametres or ParametresMarche()
    application = creer_application(
        service="marche",
        titre="Marché : la boutique de la communauté",
        parametres=p,
        routeurs=[
            catalogue.routeur,
            commandes.routeur,
            vendeur.routeur,
            equipe.routeur,
            moi.routeur,
        ],
    )
    # Photos des produits et des boutiques, toutes publiques.
    dossier = Path(p.dossier_medias)
    dossier.mkdir(parents=True, exist_ok=True)
    application.mount("/medias", StaticFiles(directory=dossier), name="medias")
    return application
