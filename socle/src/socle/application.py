"""Fabrique d'application FastAPI commune à tous les services."""

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from socle.db import creer_moteur, fabrique_sessions
from socle.journaux import configurer_journaux
from socle.security import VerificateurJetons
from socle.settings import ParametresService
from socle.simulation import Aiguillage

journal = logging.getLogger("socle.application")

CONFLIT = (
    "Cette fiche vient d'être enregistrée ou modifiée par ailleurs. Rechargez la page, puis "
    "reprenez si besoin."
)

EN_TETES_SECURITE = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


def creer_application(
    *,
    service: str,
    titre: str,
    parametres: ParametresService,
    routeurs: list[APIRouter],
    cle_publique_pem: str | None = None,
    version: str = "0.1.0",
) -> FastAPI:
    """Crée l'application : base de données, vérification des jetons, CORS, santé, routes.

    Le moteur de base est créé tout de suite (il ne se connecte qu'à la première requête) et
    fermé à l'arrêt du service.
    """
    configurer_journaux(service)
    moteur = creer_moteur(
        parametres.database_url, pool=parametres.db_pool, schema=parametres.db_schema
    )

    @asynccontextmanager
    async def cycle_de_vie(_: FastAPI) -> AsyncIterator[None]:
        yield
        if (bac := getattr(app.state, "simulation", None)) is not None:
            await bac.fermer()
        await moteur.dispose()

    app = FastAPI(title=titre, version=version, lifespan=cycle_de_vie)
    app.state.parametres = parametres
    app.state.moteur = moteur
    app.state.sessions = fabrique_sessions(moteur)
    cle = cle_publique_pem or parametres.jwt_cle_publique
    app.state.verificateur = (
        VerificateurJetons(cle, emetteur=parametres.jwt_emetteur, audience=parametres.jwt_audience)
        if cle
        else None
    )

    # Avant CORS, qui l'entoure : une réponse de la simulation passe aussi par lui.
    app.add_middleware(Aiguillage, principale=app)
    if parametres.cors_origines:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=parametres.cors_origines,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.middleware("http")
    async def en_tetes_securite(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        reponse = await call_next(request)
        for nom, valeur in EN_TETES_SECURITE.items():
            reponse.headers.setdefault(nom, valeur)
        return reponse

    @app.exception_handler(IntegrityError)
    async def conflit_en_base(request: Request, exc: IntegrityError) -> JSONResponse:
        """Deux écritures simultanées de la même fiche : la base en refuse une. La personne
        reçoit un conflit clair, pas une « erreur interne » ; la donnée est restée juste. Seule
        la première ligne de l'erreur est journalisée : elle nomme la contrainte, pas les
        valeurs."""
        journal.warning(
            "Conflit en base sur %s %s : %s",
            request.method,
            request.url.path,
            str(exc.orig).splitlines()[0] if exc.orig else "contrainte",
        )
        return JSONResponse({"detail": CONFLIT}, status_code=status.HTTP_409_CONFLICT)

    @app.get("/sante", tags=["supervision"], summary="État du service")
    async def sante() -> dict[str, str]:
        async with app.state.sessions() as session:
            await session.execute(text("select 1"))
        return {"statut": "ok", "service": service}

    for routeur in routeurs:
        app.include_router(routeur)
    return app
