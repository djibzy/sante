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

from marche.config import ParametresMarche
from marche.main import creer_app

URL = os.environ.get(
    "MARCHE_TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres@localhost:5432/marche_test",
)
RACINE = Path(__file__).resolve().parents[1]
CLE = Ed25519PrivateKey.generate()  # joue le rôle du service Comptes pendant les tests
CLE_PUBLIQUE = (
    CLE.public_key()
    .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    .decode()
)


def jeton(
    roles: list[str] | None = None, nom: str = "Awa Traoré", compte: str = ""
) -> dict[str, str]:
    """En-tête d'autorisation avec un jeton signé comme le ferait le service Comptes."""
    maintenant = datetime.now(UTC)
    valeur = jwt.encode(
        {
            "iss": "comptes",
            "aud": "sante",
            "sub": compte or str(uuid4()),
            "iat": maintenant,
            "exp": maintenant + timedelta(minutes=15),
            "name": nom,
            "lang": "fr",
            "roles": roles or [],
            "phone_number": "+22370000001",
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


class Voisins:
    """Les services Comptes (bot) et Bibou (catalogue), imités."""

    def __init__(self) -> None:
        self.messages: list[tuple[str, str]] = []  # compte, texte
        self.equipe: list[str] = []  # messages à toute l'équipe
        self.sms: list[str] = []
        self.relies = 1
        self.fiches: list[dict[str, Any]] = []
        self.en_panne = False
        self.ventes: list[tuple[str, list[dict[str, Any]]]] = []  # commande, articles

    def repondre(self, requete: httpx.Request) -> httpx.Response:
        if self.en_panne:
            return httpx.Response(503)
        chemin = requete.url.path
        if requete.url.host == "comptes":
            assert requete.headers["X-Cle-Service"] == "cle"
            corps = json.loads(requete.content)
            assert corps["source"] == "marche"
            if chemin.endswith("/equipe"):
                assert corps["role"] == "marche:admin"
                self.equipe.append(corps["texte"])
                return httpx.Response(200, json={"relies": 1, "non_relies": 0, "par_sms": 0})
            if corps.get("texte_sms"):
                self.sms.append(corps["texte_sms"])
            self.messages += [(m["compte_id"], m["texte"]) for m in corps["messages"]]
            return httpx.Response(200, json={"relies": self.relies, "non_relies": 1 - self.relies})
        if chemin.startswith("/interne/v1/ventes-marche/"):
            assert requete.method == "PUT" and requete.headers["X-Cle-Service"] == "cle"
            articles = json.loads(requete.content)["articles"]
            self.ventes.append((chemin.rpartition("/")[2], articles))
            return httpx.Response(204)
        if chemin == "/api/v1/rayons":
            return httpx.Response(200, json=[{"slug": "tuniques", "univers": "tenues"}])
        if chemin == "/api/v1/produits":
            page = int(requete.url.params["page"])
            lot = self.fiches[(page - 1) * 60 : page * 60]
            return httpx.Response(200, json={"elements": lot, "total": len(self.fiches)})
        slug = chemin.rpartition("/")[2]
        return httpx.Response(200, json=next(f for f in self.fiches if f["slug"] == slug))


@pytest.fixture
def voisins(monkeypatch: pytest.MonkeyPatch) -> Voisins:
    faux = Voisins()
    vrai = httpx.AsyncClient

    class Client(vrai):  # type: ignore[misc,valid-type]
        def __init__(self, **options: Any) -> None:
            options.setdefault("transport", httpx.MockTransport(faux.repondre))
            super().__init__(**options)

    monkeypatch.setattr(httpx, "AsyncClient", Client)
    return faux


@pytest.fixture
async def app(tmp_path: Path, voisins: Voisins) -> AsyncIterator[FastAPI]:
    application = creer_app(
        ParametresMarche(
            database_url=URL,
            environnement="test",
            db_pool=False,
            jwt_cle_publique=CLE_PUBLIQUE,
            url_publique="https://marche.test",
            url_comptes="http://comptes",
            cle_services=SecretStr("cle"),
            url_bibou="http://bibou",
            url_publique_bibou="https://boutique.test",
            dossier_medias=str(tmp_path / "medias"),
        )
    )
    yield application
    await application.state.moteur.dispose()
    await _executer("TRUNCATE boutiques, commandes, journal_audit, limites_debit CASCADE")


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
