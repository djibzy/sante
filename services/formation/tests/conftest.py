import asyncio
import json
import os
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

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

from formation import passage
from formation.config import ParametresFormation
from formation.main import creer_app
from socle.publication import GENRES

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


def jeton(
    roles: list[str] | None = None,
    nom: str = "Étudiante",
    telephone: str = "",
    publie: list[str] | None = None,
    compte: UUID | None = None,
) -> dict[str, str]:
    """En-tête d'autorisation avec un jeton signé comme le ferait le service Comptes."""
    maintenant = datetime.now(UTC)
    valeur = jwt.encode(
        {
            "iss": "comptes",
            "aud": "sante",
            "sub": str(compte or uuid4()),
            "iat": maintenant,
            "exp": maintenant + timedelta(minutes=15),
            "name": nom,
            "lang": "fr",
            "roles": roles or [],
            # L'équipe des tests publie seule ; tests/test_accords.py essaie l'inverse.
            "publie": sorted(GENRES) if publie is None else publie,
            "phone_number": telephone,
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
    await _executer(
        "TRUNCATE demandes_publication, "
        "abonnements, promotions, paiements, membres_equipe, rappels_envoyes, "
        "groupes, codes_groupe, reglages, medias, factures, "
        "journal_audit, limites_debit RESTART IDENTITY CASCADE"
    )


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


class Bot:
    """Le service Comptes, imité : messages remis au bot et rôles donnés."""

    def __init__(self) -> None:
        self.direction: list[str] = []
        self.recus: list[tuple[str, str]] = []  # compte, texte
        self.roles: list[tuple[str, bool]] = []  # rôle, retiré
        self.compte_id = str(uuid4())
        self.en_panne = False
        self.boutons: list[dict[str, str]] = []  # sous les messages privés
        self.groupe: list[dict[str, Any]] = []  # actions demandées dans les groupes
        self.refus: set[str] = set()  # actions que Telegram refuse

    def dits(self) -> list[str]:
        """Les messages écrits dans les groupes."""
        return [a["texte"] for a in self.groupe if a["action"] == "message"]

    def repondre(self, requete: httpx.Request) -> httpx.Response:
        assert requete.headers["X-Cle-Service"] == "cle"
        if self.en_panne:
            return httpx.Response(503)
        if requete.url.path == "/interne/v1/telegram/bot":
            return httpx.Response(200, json={"nom": "EssaiBot", "droits": "invite_users"})
        if requete.method == "GET":
            etat = {"titre": "Staffs", "administrateur": True, "manquants": [], "membres": 12}
            return httpx.Response(200, json=etat)
        corps = json.loads(requete.content)
        assert corps["source"] == "formation"
        if requete.url.path == "/interne/v1/telegram/messages":
            self.recus += [(m["compte_id"], m["texte"]) for m in corps["messages"]]
            self.boutons += [m["bouton"] for m in corps["messages"] if "bouton" in m]
            return httpx.Response(200, json={"relies": len(corps["messages"]), "non_relies": 0})
        if requete.url.path == "/interne/v1/direction/messages":
            self.direction.append(corps["texte"])
            return httpx.Response(200, json={"envoyes": 1})
        if requete.url.path.endswith("/actions"):
            if corps["action"] in self.refus:
                return httpx.Response(409, json={"detail": "not enough rights"})
            self.groupe.append({**corps, "groupe": requete.url.path.split("/")[-2]})
            bilan = {"message_id": len(self.groupe), "lien": "https://t.me/+Staffs123"}
            return httpx.Response(200, json=bilan)
        assert requete.url.path == "/interne/v1/roles"
        if corps["telephone"] == "+22370000099":
            return httpx.Response(404, json={"detail": "Aucun compte à ce numéro"})
        self.roles.append((corps["role"], corps["retirer"]))
        personne = {"compte_id": self.compte_id, "nom": "Dr Awa", "telephone": corps["telephone"]}
        return httpx.Response(200, json={**personne, "roles": []})


@pytest.fixture
def bot(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> Bot:
    faux = Bot()
    app.state.parametres.url_comptes = "http://comptes"
    app.state.parametres.cle_services = SecretStr("cle")
    vrai = httpx.AsyncClient

    class Client(vrai):  # type: ignore[misc,valid-type]
        def __init__(self, **options: Any) -> None:
            options.setdefault("transport", httpx.MockTransport(faux.repondre))
            super().__init__(**options)

    monkeypatch.setattr(httpx, "AsyncClient", Client)
    return faux


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
