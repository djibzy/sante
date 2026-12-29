"""La simulation : chaque personnage voit ses écrans, et rien ne touche aux vraies données."""

from datetime import timedelta
from typing import Any

import jwt
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import func, select

from campagnes.models import Affectation, Campagne, Fichier, Profil
from socle.personnages import PERSONNAGES, personnage
from socle.simulation import revendications

from .conftest import CLE

API = "/api/v1"
ECRANS = [
    ("visiteur", "/evenements"),
    ("nouveau", "/demande"),
    ("benevole", "/espace-benevole"),
    ("benevole", "/espace-benevole/digital"),
    ("partenaire", "/espace-partenaire"),
    ("responsable", "/campagnes"),
    ("tresorier", "/campagnes"),
    ("direction", "/campagnes"),
    ("proprietaire", "/admin/membres"),
]


def comme(cle: str) -> dict[str, str]:
    """Le jeton que Comptes donne pour ce personnage."""
    p = personnage("campagnes", cle)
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
            for m in (Campagne, Profil, Affectation, Fichier)
        ]


@pytest.mark.parametrize("cle, chemin", ECRANS)
async def test_chaque_personnage_lit_ses_ecrans(client: AsyncClient, cle: str, chemin: str) -> None:
    vu = await client.get(f"{API}{chemin}", headers=comme(cle))
    assert await ok(vu)


def test_tous_les_personnages_sont_essayes() -> None:
    essayes = {cle for cle, _ in ECRANS}
    assert essayes == {p.cle for p in PERSONNAGES if p.outil == "campagnes"}


async def test_un_benevole_prend_la_mission_du_jour(app: FastAPI, client: AsyncClient) -> None:
    avant = await compter(app)
    lui = comme("benevole")
    await client.post(f"{API}/simulation/recommencer", headers=lui)
    vu = await ok(await client.get(f"{API}/espace-benevole/digital", headers=lui))
    plan = vu["campagnes"][0]["plans"][0]
    await ok(
        await client.post(
            f"{API}/espace-benevole/digital/choix",
            headers=lui,
            json={"plan_id": plan["id"], "offres": [plan["offres"][0]["id"]]},
        ),
        201,
    )
    apres = await ok(await client.get(f"{API}/espace-benevole/digital", headers=lui))
    assert apres["campagnes"][0]["missions"]
    # Le trésorier n'ouvre que le budget, comme un vrai trésorier.
    tresorier = comme("tresorier")
    ref = vu["campagnes"][0]["reference"]
    poste = {"poste": "Transport (exemple)", "prevu": 10_000}
    await ok(await client.post(f"{API}/campagnes/{ref}/budget", headers=tresorier, json=poste), 201)
    await ok(await client.get(f"{API}/campagnes/{ref}/fichiers", headers=tresorier), 403)
    assert await compter(app) == avant
