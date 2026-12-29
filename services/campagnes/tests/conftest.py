import asyncio
import os
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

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

from campagnes import horloge
from campagnes.config import ParametresCampagnes
from campagnes.main import creer_app
from socle.publication import GENRES

URL = os.environ.get(
    "CAMPAGNES_TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres@localhost:5432/campagnes_test",
)
RACINE = Path(__file__).resolve().parents[1]
CLE = Ed25519PrivateKey.generate()  # joue le rôle du service Comptes pendant les tests
CLE_PUBLIQUE = (
    CLE.public_key()
    .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    .decode()
)
# « Maintenant », pour tous les tests : mardi 1er décembre 2026, midi à Bamako (UTC).
MIDI = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def jeton(
    roles: list[str] | None = None,
    nom: str = "Compte",
    compte: UUID | None = None,
    telephone: str = "",
    *,
    second_facteur: bool = False,
    publie: list[str] | None = None,
) -> dict[str, str]:
    """En-tête d'autorisation avec un jeton signé comme le ferait le service Comptes.
    `second_facteur` : la session a été ouverte avec le second code de connexion."""
    maintenant = datetime.now(UTC)
    valeur = jwt.encode(
        {
            "iss": "comptes",
            "aud": "sante",
            "sub": str(compte or uuid4()),
            "iat": maintenant,
            "exp": maintenant + timedelta(minutes=15),
            "name": nom,
            "phone_number": telephone,
            "lang": "fr",
            "roles": roles or [],
            # L'équipe des tests publie seule ; tests/test_accords.py essaie l'inverse.
            "publie": sorted(GENRES) if publie is None else publie,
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


@pytest.fixture(autouse=True)
def midi(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(horloge, "maintenant", lambda: MIDI)


@pytest.fixture
async def app(tmp_path: Path) -> AsyncIterator[FastAPI]:
    parametres = ParametresCampagnes(
        database_url=URL,
        environnement="test",
        db_pool=False,
        jwt_cle_publique=CLE_PUBLIQUE,
        # Les fichiers déposés pendant un test restent dans son dossier temporaire.
        dossier_fichiers=str(tmp_path / "fichiers"),
    )
    application = creer_app(parametres)
    yield application
    await application.state.moteur.dispose()
    await _executer(
        "TRUNCATE structures, campagnes, profils, membres, demandes_acces, compteurs, reglages, "
        "journal_audit, limites_debit RESTART IDENTITY CASCADE"
    )


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
