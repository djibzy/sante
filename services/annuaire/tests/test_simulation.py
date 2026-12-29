"""La simulation : chaque personnage voit ses écrans, et rien ne touche aux vraies données."""

from datetime import timedelta
from typing import Any

import jwt
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import func, select

from annuaire.models import Centre, Signalement
from socle.personnages import PERSONNAGES, personnage
from socle.simulation import revendications

from .conftest import CLE

API = "/api/v1"
ECRANS = [
    ("visiteur", "/centres"),
    ("verificateur", "/equipe/centres"),
    ("gestion", "/equipe/bilan"),
]


def comme(cle: str) -> dict[str, str]:
    """Le jeton que Comptes donne pour ce personnage."""
    p = personnage("annuaire", cle)
    assert p is not None
    contenu = revendications(p, emetteur="comptes", duree=timedelta(minutes=15))
    return {"Authorization": f"Bearer {jwt.encode(contenu, CLE, algorithm='EdDSA')}"}


async def ok(reponse: Any, attendu: int = 200) -> Any:
    assert reponse.status_code == attendu, reponse.text
    assert reponse.headers["x-simulation"] == "1"
    return reponse.json() if reponse.content else None


async def compter(app: FastAPI) -> list[int]:
    async with app.state.sessions() as session:
        return [
            await session.scalar(select(func.count()).select_from(m)) or 0
            for m in (Centre, Signalement)
        ]


@pytest.mark.parametrize("cle, chemin", ECRANS)
async def test_chaque_personnage_lit_ses_ecrans(client: AsyncClient, cle: str, chemin: str) -> None:
    vu = await client.get(f"{API}{chemin}", headers=comme(cle))
    assert await ok(vu)


def test_tous_les_personnages_sont_essayes() -> None:
    essayes = {cle for cle, _ in ECRANS}
    assert essayes == {p.cle for p in PERSONNAGES if p.outil == "annuaire"}


async def test_les_centres_d_exemple_restent_dans_la_simulation(
    app: FastAPI, client: AsyncClient
) -> None:
    trouves = await ok(await client.get(f"{API}/centres?q=hopital", headers=comme("visiteur")))
    assert "Hôpital Exemple" in str(trouves)
    vrais = await client.get(f"{API}/centres")
    assert "Exemple" not in vrais.text and "x-simulation" not in vrais.headers
    assert await compter(app) == [0, 0]
