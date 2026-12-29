"""La simulation : chaque personnage voit ses écrans, et rien ne touche aux vraies données."""

from datetime import timedelta
from typing import Any

import jwt
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.orm import undefer

from professionnels.models import Annonce, Message, Photo, Profil
from socle.personnages import PERSONNAGES, personnage
from socle.simulation import revendications

from .conftest import CLE

API = "/api/v1"
ECRANS = [
    ("visiteur", "/formations"),
    ("nouveau", "/notice"),
    ("membre", "/canal"),
    ("membre", "/annonces?type=emploi"),
    ("membre", "/moi/carte"),
    ("employeur", "/employeurs/annonces"),
    ("moderateur", "/equipe/demandes"),
    ("gestion", "/equipe/annonces"),
]


def comme(cle: str) -> dict[str, str]:
    """Le jeton que Comptes donne pour ce personnage."""
    p = personnage("professionnels", cle)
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
            for m in (Profil, Annonce, Message, Photo)
        ]


@pytest.mark.parametrize("cle, chemin", ECRANS)
async def test_chaque_personnage_lit_ses_ecrans(client: AsyncClient, cle: str, chemin: str) -> None:
    vu = await client.get(f"{API}{chemin}", headers=comme(cle))
    assert await ok(vu)


def test_tous_les_personnages_sont_essayes() -> None:
    essayes = {cle for cle, _ in ECRANS}
    assert essayes == {p.cle for p in PERSONNAGES if p.outil == "professionnels"}


async def test_un_diplome_d_exemple_se_verifie(app: FastAPI, client: AsyncClient) -> None:
    avant = await compter(app)
    await client.post(f"{API}/simulation/recommencer", headers=comme("moderateur"))
    demandes = await ok(await client.get(f"{API}/equipe/demandes", headers=comme("moderateur")))
    texte = str(demandes)
    assert "Bintou Exemple" in texte
    async with app.state.simulation.app().state.sessions() as session:
        photo = await session.scalar(select(Photo).options(undefer(Photo.contenu)))
        assert photo is not None and b"JFIF" not in photo.contenu  # chiffrée, comme une vraie
    vue = await client.get(
        f"{API}/equipe/demandes/{photo.profil_id}/photos/{photo.id}", headers=comme("moderateur")
    )
    assert vue.status_code == 200, vue.text
    assert await compter(app) == avant
