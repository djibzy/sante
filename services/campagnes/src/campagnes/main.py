"""Point d'entrée : uvicorn campagnes.main:creer_app --factory"""

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

from campagnes.config import ParametresCampagnes
from campagnes.routes import (
    accords,
    accueil,
    annonces,
    apercus,
    bibliotheque,
    bilan,
    campagnes,
    captures,
    catalogue,
    classement,
    compte,
    coordination,
    engagements,
    espaces,
    evenements,
    fichiers,
    habilitations,
    identite,
    indicateurs,
    journal,
    messagerie,
    missions_digitales,
    moyens,
    parcours,
    pilotage,
    propositions,
    rappels_benevole,
    rapports,
    signalements,
    statistiques,
    suppressions,
    tableau,
)
from campagnes.simulation import EXEMPLES
from socle.application import creer_application
from socle.simulation import avec_simulation


def creer_app(parametres: ParametresCampagnes | None = None) -> FastAPI:
    return avec_simulation(_creer(parametres or ParametresCampagnes()), _creer, EXEMPLES)


def _creer(parametres: ParametresCampagnes) -> FastAPI:
    app = creer_application(
        service="campagnes",
        titre="Campagnes : préparer, coordonner et évaluer une campagne de sensibilisation",
        parametres=parametres,
        routeurs=[
            habilitations.routeur,
            campagnes.routeur,
            coordination.routeur,
            classement.routeur,
            tableau.routeur,
            missions_digitales.routeur,
            accords.routeur,
            bibliotheque.routeur,
            statistiques.routeur,
            captures.routeur,
            espaces.routeur,
            catalogue.routeur,
            accueil.routeur,
            propositions.routeur,
            evenements.routeur,
            rapports.routeur,
            apercus.routeur,
            rappels_benevole.routeur,
            bilan.routeur,
            identite.routeur,
            compte.routeur,
            suppressions.routeur,
            engagements.routeur,
            parcours.routeur,
            signalements.routeur,
            pilotage.routeur,
            indicateurs.routeur,
            moyens.routeur,
            fichiers.routeur,
            journal.routeur,
            annonces.routeur,
            messagerie.routeur,
        ],
    )

    @app.middleware("http")
    async def sans_cache(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Fiches, missions, relevés : chaque réponse dépend de qui la demande. Ni le
        navigateur d'un téléphone partagé ni un relais ne doit en garder une copie."""
        reponse = await call_next(request)
        # Seule exception : une image de la page d'accueil, publique et la même pour tous.
        if not (request.url.path.startswith(accueil.IMAGES) and reponse.status_code == 200):
            reponse.headers["Cache-Control"] = "no-store"
        return reponse

    return app
