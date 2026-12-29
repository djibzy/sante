"""Point d'entrée : uvicorn marche.main:creer_app --factory"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from marche.config import ParametresMarche
from marche.routes import catalogue, commandes, equipe, moi, vendeur
from marche.simulation import EXEMPLES
from socle.application import creer_application
from socle.simulation import avec_simulation


def creer_app(parametres: ParametresMarche | None = None) -> FastAPI:
    return avec_simulation(_creer(parametres or ParametresMarche()), _creer, EXEMPLES)


def _creer(p: ParametresMarche) -> FastAPI:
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
