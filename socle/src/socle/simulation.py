"""Voir et essayer un outil comme l'un de ses utilisateurs, sans aucun effet réel.

Comptes donne au gestionnaire un jeton de simulation : signé avec la même clé, mais pour une autre
audience, au nom d'un personnage inventé (socle.personnages). Les vraies routes le refusent. Une
requête qui le porte est servie par une seconde application du même service, avec le même code :

- sa base est un schéma PostgreSQL à part (`simulation`), seul dans son `search_path` : une table
  absente est une erreur, jamais une lecture dans les vraies données ;
- ses réglages sont ceux du service, sans aucune adresse ni clé vers l'extérieur : ni SMS, ni
  Telegram, ni paiement, ni autre service ;
- ses fichiers vont dans un dossier `simulation`.

Tout s'essaie donc jusqu'au bout. Le schéma est refait avec ses exemples au premier usage de chaque
jour, après une mise à jour du code, ou quand le gestionnaire recommence.
"""

import asyncio
import hashlib
import inspect
import logging
import secrets
import shutil
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
import jwt
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import MetaData, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.schema import CreateTable
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from socle.db import creer_moteur
from socle.personnages import PERSONNAGES, Personnage, personnage
from socle.security import JetonInvalide, Principal, VerificateurJetons
from socle.settings import ParametresService

journal = logging.getLogger("socle.simulation")

AUDIENCE = "sante-simulation"
SCHEMA = "simulation"
RECOMMENCER = "/api/v1/simulation/recommencer"
_VERROU = 7_304_221  # verrou PostgreSQL : un seul processus refait le schéma


class Graine:
    """De quoi écrire les exemples : la base de la simulation, et son API au nom d'un personnage
    (les règles du service s'appliquent alors, comme pour une vraie saisie)."""

    def __init__(self, app: FastAPI, outil: str, secret: str) -> None:
        self.app = app
        self._outil = outil
        self._secret = secret

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self.app.state.sessions() as session:
            yield session
            await session.commit()

    async def appeler(
        self, qui: str, methode: str, chemin: str, *, attendu: int | None = None, **options: Any
    ) -> Any:
        """Un appel à l'API ; l'erreur dit laquelle a refusé, et pourquoi."""
        p = personnage(self._outil, qui)
        assert p is not None, qui
        jeton = f"{self._secret}.{p.cle}"
        entetes = {} if p.anonyme else {"Authorization": f"Bearer {jeton}"}
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url="http://simulation"
        ) as client:
            reponse = await client.request(methode, chemin, headers=entetes, **options)
        if reponse.is_error or (attendu is not None and reponse.status_code != attendu):
            raise RuntimeError(f"{methode} {chemin} : {reponse.status_code} {reponse.text[:500]}")
        return reponse.json() if reponse.content else None


@dataclass(frozen=True)
class Exemples:
    """Ce qu'un service donne pour être simulé."""

    outil: str
    metadata: MetaData
    remplir: Callable[[Graine], Awaitable[None]]
    # Fonctions SQL que le service attend dans son schéma, créées avant les tables.
    prealables: tuple[str, ...] = ()
    # Réglages propres à la simulation, en plus de ceux que `reglages_neutres` coupe.
    reglages: dict[str, Any] = field(default_factory=dict)
    # Réglages qui nomment un dossier de fichiers : la simulation a le sien.
    dossiers: tuple[str, ...] = ()


def reglages_neutres[P: ParametresService](parametres: P, exemples: Exemples) -> P:
    """Les réglages du service, sans rien qui mène dehors. Les champs sont coupés par leur nom :
    une adresse ou une clé ajoutée plus tard l'est aussi."""
    coupes: dict[str, Any] = {}
    for nom, champ in type(parametres).model_fields.items():
        valeur = getattr(parametres, nom)
        if nom in ("jwt_cle_publique", "database_url") or nom.startswith("url_publique"):
            continue
        if isinstance(valeur, SecretStr):
            coupes[nom] = SecretStr("")
        elif nom.startswith("url_"):
            coupes[nom] = ""
        elif nom == "sms_fournisseur":
            coupes[nom] = champ.default  # « journal »
    for nom in exemples.dossiers:
        coupes[nom] = str(Path(getattr(parametres, nom)) / SCHEMA)
    return parametres.model_copy(
        update={
            **coupes,
            "db_schema": SCHEMA,
            "jwt_audience": AUDIENCE,
            "cors_origines": [],
            "second_facteur_exige": False,
            **exemples.reglages,
        }
    )


class _Verificateur(VerificateurJetons):
    """Les jetons de simulation et, pendant l'écriture des exemples, ceux de la graine : un secret
    tiré par ce processus, qui n'en sort pas et n'ouvre que la simulation."""

    def __init__(self, cle_publique_pem: str, *, emetteur: str, outil: str, secret: str) -> None:
        super().__init__(cle_publique_pem, emetteur=emetteur, audience=AUDIENCE)
        self._outil = outil
        self._secret = secret

    def verifier(self, jeton: str) -> Principal:
        secret, _, cle = jeton.partition(".")
        if secrets.compare_digest(secret.encode(), self._secret.encode()):
            trouve = personnage(self._outil, cle)
            if trouve is None:
                raise JetonInvalide("personnage inconnu")
            return principal_de(trouve)
        return super().verifier(jeton)


def principal_de(p: Personnage) -> Principal:
    return Principal(p.id, p.nom, "fr", frozenset(p.roles), p.telephone, second_facteur=True)


class BacASable:
    """La seconde application d'un service, et le schéma où elle écrit."""

    def __init__(
        self,
        parametres: ParametresService,
        cle_publique_pem: str,
        creer: Callable[[Any], FastAPI],
        exemples: Exemples,
    ) -> None:
        self._parametres = reglages_neutres(parametres, exemples)
        self._cle = cle_publique_pem
        self._creer = creer
        self._exemples = exemples
        self._secret = secrets.token_urlsafe(32)
        self._app: FastAPI | None = None
        self._pret = ""
        self._attente = asyncio.Lock()
        self.verificateur = VerificateurJetons(
            cle_publique_pem, emetteur=parametres.jwt_emetteur, audience=AUDIENCE
        )
        self._empreinte = self._calculer_empreinte()

    def _calculer_empreinte(self) -> str:
        """Change avec les tables ou avec les exemples : la simulation est alors refaite."""
        tables = "".join(str(CreateTable(t)) for t in self._exemples.metadata.sorted_tables)
        source = inspect.getsource(inspect.getmodule(self._exemples.remplir))  # type: ignore[arg-type]
        return hashlib.sha256((tables + source).encode()).hexdigest()[:16]

    @property
    def outil(self) -> str:
        return self._exemples.outil

    def app(self) -> FastAPI:
        if self._app is None:
            app = self._creer(self._parametres)
            if app.state.parametres.db_schema != SCHEMA:
                raise RuntimeError("La simulation doit garder son schéma")
            app.state.verificateur = _Verificateur(
                self._cle,
                emetteur=self._parametres.jwt_emetteur,
                outil=self.outil,
                secret=self._secret,
            )
            self._app = app
        return self._app

    def _marque(self) -> str:
        return f"{datetime.now(UTC):%Y-%m-%d} {self._empreinte}"

    async def preparer(self, *, recommencer: bool = False) -> FastAPI:
        app = self.app()
        marque = self._marque()
        if self._pret == marque and not recommencer:
            return app
        async with self._attente:
            if self._pret != marque or recommencer:
                await self._refaire(app, marque, recommencer)
                self._pret = marque
        return app

    async def _refaire(self, app: FastAPI, marque: str, recommencer: bool) -> None:
        # Un moteur à part, qui voit aussi `public` : les tables y sont nommées en entier, et les
        # extensions (index de recherche) ne vivent que là.
        moteur = creer_moteur(self._parametres.database_url, pool=False)
        try:
            async with moteur.connect() as garde:
                await garde.execute(text("SELECT pg_advisory_lock(:v)"), {"v": _VERROU})
                await garde.commit()
                try:
                    lue = await garde.scalar(
                        text(
                            "SELECT obj_description(oid, 'pg_namespace') FROM pg_namespace "
                            "WHERE nspname = :s"
                        ),
                        {"s": SCHEMA},
                    )
                    await garde.commit()
                    if lue == marque and not recommencer:
                        return
                    async with moteur.begin() as connexion:
                        await connexion.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE"))
                        await connexion.execute(text(f"CREATE SCHEMA {SCHEMA}"))
                        await connexion.execute(text(f"SET LOCAL search_path = {SCHEMA}, public"))
                        for requete in self._exemples.prealables:
                            await connexion.execute(text(requete))
                        traduite = await connexion.execution_options(
                            schema_translate_map={None: SCHEMA}
                        )
                        await traduite.run_sync(self._exemples.metadata.create_all)
                    self._vider_dossiers()
                    # Les connexions gardées connaissent encore les tables d'avant.
                    await app.state.moteur.dispose()
                    await self._exemples.remplir(Graine(app, self.outil, self._secret))
                    # Écrite en dernier : un remplissage interrompu recommence.
                    await garde.execute(text(f"COMMENT ON SCHEMA {SCHEMA} IS '{marque}'"))
                    await garde.commit()
                    journal.info("Simulation refaite : %s", self.outil)
                finally:
                    await garde.rollback()
                    await garde.execute(text("SELECT pg_advisory_unlock(:v)"), {"v": _VERROU})
                    await garde.commit()
        finally:
            await moteur.dispose()

    def _vider_dossiers(self) -> None:
        for nom in self._exemples.dossiers:
            dossier = Path(getattr(self._parametres, nom))
            if dossier.name != SCHEMA:
                raise RuntimeError("Le dossier de la simulation doit lui être réservé")
            if dossier.exists():
                shutil.rmtree(dossier)
            dossier.mkdir(parents=True)

    async def fermer(self) -> None:
        if self._app is not None:
            await self._app.state.moteur.dispose()


def _jeton_de_simulation(entetes: Headers) -> str | None:
    """Le jeton, s'il se dit de simulation. Rien n'est cru ici : il n'est qu'aiguillé."""
    genre, _, jeton = entetes.get("authorization", "").partition(" ")
    if genre.lower() != "bearer":
        return None
    try:
        lu = jwt.decode(jeton, options={"verify_signature": False})
    except jwt.PyJWTError:
        return None
    return jeton if lu.get("aud") == AUDIENCE else None


class Aiguillage:
    """Envoie une requête de simulation à la seconde application ; toutes les autres continuent
    vers la vraie, sans détour."""

    def __init__(self, app: ASGIApp, principale: FastAPI) -> None:
        self.app = app
        self.principale = principale

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # La seconde application a le même aiguillage, qu'elle ne doit pas reprendre.
        dedans = self.principale.state.parametres.db_schema == SCHEMA
        a_lire = scope["type"] == "http" and not dedans
        jeton = _jeton_de_simulation(Headers(scope=scope)) if a_lire else None
        if jeton is None:
            await self.app(scope, receive, send)
            return
        await self._simuler(jeton, scope, receive, send)

    async def _simuler(self, jeton: str, scope: Scope, receive: Receive, send: Send) -> None:
        async def refuser(statut: int, message: str) -> None:
            reponse: Response = JSONResponse({"detail": message}, status_code=statut)
            await reponse(scope, receive, send)

        bac: BacASable | None = getattr(self.principale.state, "simulation", None)
        if bac is None:
            return await refuser(404, "Cet outil ne se simule pas")
        try:
            principal = bac.verificateur.verifier(jeton)
        except (JetonInvalide, ValueError):
            return await refuser(401, "Session expirée ou invalide")
        if not scope["path"].startswith("/api/"):
            return await refuser(404, "Introuvable")
        if (qui := _personnage_de(principal.id, bac.outil)) is None:
            return await refuser(403, "Ce personnage est celui d'un autre outil")
        recommencer = scope["path"] == RECOMMENCER and scope["method"] == "POST"
        try:
            app = await bac.preparer(recommencer=recommencer)
        except Exception:
            journal.exception("Simulation impossible : %s", bac.outil)
            return await refuser(503, "La simulation ne démarre pas. Vos vraies données vont bien.")
        if recommencer:
            return await Response(status_code=204)(scope, receive, send)

        entetes = [
            (nom, valeur)
            for nom, valeur in scope["headers"]
            # Un visiteur n'a pas de compte : la suite ne doit pas en voir un.
            if not (qui.anonyme and nom == b"authorization") and nom != b"cookie"
        ]

        async def marquer(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)["X-Simulation"] = "1"
            await send(message)

        await app({**scope, "headers": entetes, "state": {}}, receive, marquer)


def revendications(p: Personnage, *, emetteur: str, duree: timedelta) -> dict[str, Any]:
    """Ce que dit un jeton de simulation : le personnage, jamais le compte du gestionnaire."""
    maintenant = datetime.now(UTC)
    return {
        "iss": emetteur,
        "aud": AUDIENCE,
        "sub": str(p.id),
        "iat": maintenant,
        "exp": maintenant + duree,
        "name": p.nom,
        "phone_number": p.telephone,
        "lang": "fr",
        "roles": list(p.roles),
        "amr": ["pwd", "otp"],
    }


def _personnage_de(identite: UUID, outil: str) -> Personnage | None:
    return next((p for p in PERSONNAGES if p.outil == outil and p.id == identite), None)


def avec_simulation(
    app: FastAPI,
    creer: Callable[[Any], FastAPI],
    exemples: Exemples,
) -> FastAPI:
    """À appeler par la fabrique d'un service, sur sa vraie application. `creer` refait la même
    avec d'autres réglages, sans simulation."""
    parametres: ParametresService = app.state.parametres
    cle = parametres.jwt_cle_publique
    if cle and not parametres.db_schema:
        app.state.simulation = BacASable(parametres, cle, creer, exemples)
    return app


def numero_fictif(rang: int) -> str:
    """Un numéro réservé à la fiction, pour les personnes des exemples (rang : 0 à 49). Les
    personnages ont les leurs (socle.personnages)."""
    return f"+130355501{50 + rang:02}"
