import asyncio
import json
import os
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import jwt
import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from prestations import calendrier
from prestations.config import ParametresPrestations
from prestations.main import creer_app

URL = os.environ.get(
    "PRESTATIONS_TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres@localhost:5432/prestations_test",
)
RACINE = Path(__file__).resolve().parents[1]
CLE = Ed25519PrivateKey.generate()  # joue le rôle du service Comptes pendant les tests
CLE_PUBLIQUE = (
    CLE.public_key()
    .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    .decode()
)


def jeton(
    roles: list[str] | None = None, nom: str = "Équipe prestations", *, second_facteur: bool = False
) -> dict[str, str]:
    """En-tête d'autorisation avec un jeton signé comme le ferait le service Comptes.

    `second_facteur` : la session a été ouverte avec le second code de connexion."""
    maintenant = datetime.now(UTC)
    valeur = jwt.encode(
        {
            "iss": "comptes",
            "aud": "sante",
            "sub": str(uuid4()),
            "iat": maintenant,
            "exp": maintenant + timedelta(minutes=15),
            "name": nom,
            "lang": "fr",
            "roles": roles or [],
            "amr": ["pwd", "otp"] if second_facteur else ["pwd"],
        },
        CLE,
        algorithm="EdDSA",
    )
    return {"Authorization": f"Bearer {valeur}"}


async def _executer(*requetes: str) -> None:
    moteur = create_async_engine(URL, poolclass=NullPool)
    async with moteur.begin() as connexion:
        for requete in requetes:
            await connexion.execute(text(requete))
    await moteur.dispose()


@pytest.fixture(scope="session", autouse=True)
def base_de_test() -> Iterator[None]:
    asyncio.run(_executer("DROP SCHEMA public CASCADE", "CREATE SCHEMA public"))
    configuration = Config(str(RACINE / "alembic.ini"))
    configuration.set_main_option("sqlalchemy.url", URL)
    command.upgrade(configuration, "head")
    yield


@pytest.fixture
async def app() -> AsyncIterator[FastAPI]:
    parametres = ParametresPrestations(
        database_url=URL,
        environnement="test",
        db_pool=False,
        jwt_cle_publique=CLE_PUBLIQUE,
    )
    application = creer_app(parametres)
    yield application
    await application.state.moteur.dispose()
    await _executer(
        "TRUNCATE partenaires, contrats, demandes, collectes, lignes_collecte, notifications, "
        "journal_audit, limites_debit, reglages, jours_feries, membres_equipe, factures, "
        "compteurs_factures, projets_studio RESTART IDENTITY CASCADE"
    )


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


class Horloge:
    """L'heure du service, placée par le test ; elle avance d'une seconde à chaque lecture."""

    def __init__(self) -> None:
        self.instant = datetime(2026, 11, 16, 8, tzinfo=UTC)  # un lundi

    def au(self, annee: int, mois: int, jour: int, heure: int = 8) -> None:
        self.instant = datetime(annee, mois, jour, heure, tzinfo=UTC)

    def lire(self) -> datetime:
        self.instant += timedelta(seconds=1)
        return self.instant


@pytest.fixture
def horloge(monkeypatch: pytest.MonkeyPatch) -> Horloge:
    valeur = Horloge()
    monkeypatch.setattr(calendrier, "maintenant", valeur.lire)
    return valeur


class Comptes:
    """Le service Comptes, imité : rôles donnés."""

    def __init__(self) -> None:
        self.roles: list[tuple[str, bool]] = []  # rôle, retiré
        self.compte_id = str(uuid4())
        self.en_panne = False

    def repondre(self, requete: httpx.Request) -> httpx.Response:
        assert requete.headers["X-Cle-Service"] == "cle"
        assert requete.url.path == "/interne/v1/roles"
        if self.en_panne:
            return httpx.Response(503)
        corps = json.loads(requete.content)
        assert corps["source"] == "prestations"
        if corps["telephone"] == "+22370000099":
            return httpx.Response(404, json={"detail": "Aucun compte à ce numéro"})
        self.roles.append((corps["role"], corps["retirer"]))
        personne = {"compte_id": self.compte_id, "nom": "Moussa", "telephone": corps["telephone"]}
        return httpx.Response(200, json={**personne, "roles": []})


@pytest.fixture
def comptes(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> Comptes:
    faux = Comptes()
    app.state.parametres.url_comptes = "http://comptes"
    app.state.parametres.cle_services = SecretStr("cle")
    vrai = httpx.AsyncClient

    class Client(vrai):  # type: ignore[misc,valid-type]
        def __init__(self, **options: Any) -> None:
            options.setdefault("transport", httpx.MockTransport(faux.repondre))
            super().__init__(**options)

    monkeypatch.setattr(httpx, "AsyncClient", Client)
    return faux
