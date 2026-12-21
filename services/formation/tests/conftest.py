import asyncio
import os
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import jwt
import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from formation import passage
from formation.config import ParametresFormation
from formation.main import creer_app

URL = os.environ.get(
    "FORMATION_TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres@localhost:5432/formation_test",
)
RACINE = Path(__file__).resolve().parents[1]
CLE = Ed25519PrivateKey.generate()  # joue le rôle du service Comptes pendant les tests
CLE_PUBLIQUE = (
    CLE.public_key()
    .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    .decode()
)


def jeton(roles: list[str] | None = None, nom: str = "Étudiante") -> dict[str, str]:
    """En-tête d'autorisation avec un jeton signé comme le ferait le service Comptes."""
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
            "amr": ["pwd"],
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
    parametres = ParametresFormation(
        database_url=URL,
        environnement="test",
        db_pool=False,
        jwt_cle_publique=CLE_PUBLIQUE,
    )
    application = creer_app(parametres)
    yield application
    await application.state.moteur.dispose()
    await _executer("TRUNCATE promotions, journal_audit, limites_debit RESTART IDENTITY CASCADE")


class Horloge:
    """L'heure du serveur, que les tests avancent à la main."""

    def __init__(self) -> None:
        self.instant = datetime(2027, 1, 11, 10, 0, tzinfo=UTC)

    def avancer(self, **duree: float) -> None:
        self.instant += timedelta(**duree)


@pytest.fixture
def horloge(monkeypatch: pytest.MonkeyPatch) -> Horloge:
    valeur = Horloge()
    monkeypatch.setattr(passage, "maintenant", lambda: valeur.instant)
    return valeur


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
