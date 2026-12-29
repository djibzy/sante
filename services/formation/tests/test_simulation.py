"""La simulation : chaque personnage voit ses écrans, et rien ne touche aux vraies données."""

from datetime import timedelta
from typing import Any

import jwt
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import func, select

from formation.models import Inscription, Promotion, Serie, Tentative
from formation.simulation import CODE_CLASSE
from socle.personnages import PERSONNAGES, identifiant, personnage
from socle.simulation import revendications

from .conftest import CLE

API = "/api/v1"
ECRANS = [
    ("visiteur", "/packs"),
    ("nouveau", "/moi/donnees"),
    ("etudiant", "/moi/donnees"),
    ("etudiant", "/staffs"),
    ("ecole", "/ecole"),
    ("relecteur", "/equipe/promotions"),
    ("gestion", "/equipe/promotions"),
    ("gestion", "/equipe/tableau"),
]


def comme(cle: str) -> dict[str, str]:
    """Le jeton que Comptes donne pour ce personnage."""
    p = personnage("formation", cle)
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
            for m in (Inscription, Serie, Promotion, Tentative)
        ]


@pytest.mark.parametrize("cle, chemin", ECRANS)
async def test_chaque_personnage_lit_ses_ecrans(client: AsyncClient, cle: str, chemin: str) -> None:
    vu = await client.get(f"{API}{chemin}", headers=comme(cle))
    assert await ok(vu)


def test_tous_les_personnages_sont_essayes() -> None:
    essayes = {cle for cle, _ in ECRANS}
    assert essayes == {p.cle for p in PERSONNAGES if p.outil == "formation"}


async def test_un_etudiant_s_exerce_et_rejoint_sa_classe(app: FastAPI, client: AsyncClient) -> None:
    avant = await compter(app)
    await client.post(f"{API}/simulation/recommencer", headers=comme("nouveau"))
    serie = identifiant("formation", "serie", "exercice")
    question = await ok(
        await client.post(f"{API}/series/{serie}/passage", headers=comme("etudiant"), json={})
    )
    assert question
    await ok(
        await client.post(
            f"{API}/inscriptions",
            headers=comme("nouveau"),
            json={
                "code": CODE_CLASSE,
                "pseudonyme": "Kadidia",
                "accepte_notice": True,
            },
        ),
        201,
    )
    assert await compter(app) == avant
