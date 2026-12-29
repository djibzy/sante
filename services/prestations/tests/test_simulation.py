"""La simulation : chaque personnage voit ses écrans, et rien ne touche aux vraies données."""

from datetime import timedelta
from typing import Any

import jwt
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import func, select

from prestations.models import Collecte, Contrat, Demande, Partenaire
from socle.personnages import CLE_PARTENAIRE, CLE_STRUCTURE, PERSONNAGES, identifiant, personnage
from socle.simulation import revendications

from .conftest import CLE

API = "/api/v1"
PRESSING = identifiant("prestations", "pressing")
ECRANS = [
    ("visiteur", "/offre"),
    ("structure", f"/contrat/CT-101/suivi?cle={CLE_STRUCTURE}"),
    ("partenaire", f"/partenaire/{PRESSING}?cle={CLE_PARTENAIRE}"),
    ("agent", "/tournee"),
    ("gestion", "/admin/contrats"),
    ("gestion", "/admin/demandes"),
    ("gestion", "/admin/factures/impayees"),
]


def comme(cle: str) -> dict[str, str]:
    """Le jeton que Comptes donne pour ce personnage."""
    p = personnage("prestations", cle)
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
            for m in (Contrat, Collecte, Demande, Partenaire)
        ]


@pytest.mark.parametrize("cle, chemin", ECRANS)
async def test_chaque_personnage_lit_ses_ecrans(client: AsyncClient, cle: str, chemin: str) -> None:
    vu = await client.get(f"{API}{chemin}", headers=comme(cle))
    assert await ok(vu)


def test_tous_les_personnages_sont_essayes() -> None:
    essayes = {cle for cle, _ in ECRANS}
    assert essayes == {p.cle for p in PERSONNAGES if p.outil == "prestations"}


async def test_une_collecte_de_la_tournee_au_lavage(app: FastAPI, client: AsyncClient) -> None:
    avant = await compter(app)
    agent = comme("agent")
    await client.post(f"{API}/simulation/recommencer", headers=agent)
    tournee = await ok(await client.get(f"{API}/tournee", headers=agent))
    assert "Clinique Exemple" in str(tournee) and "Maternité Exemple" in str(tournee)
    bon = await ok(
        await client.post(
            f"{API}/collectes",
            headers=agent,
            json={
                "contrat_id": str(identifiant("prestations", "clinique")),
                "jour": tournee["jour"],
                "lignes": [{"article": "blouse", "quantite": 4}],
                "sacs": 1,
                "remis_par": "Surveillante Exemple",
            },
        ),
        201,
    )
    await ok(await client.post(f"{API}/collectes/{bon['reference']}/depot", headers=agent, json={}))
    chez_lui = await ok(
        await client.post(
            f"{API}/partenaire/{PRESSING}/collectes/{bon['reference']}/prete?cle={CLE_PARTENAIRE}",
            headers=comme("partenaire"),
            json={},
        )
    )
    assert chez_lui
    impayees = await ok(
        await client.get(f"{API}/admin/factures/impayees", headers=comme("gestion"))
    )
    assert "Clinique Exemple" in str(impayees)
    assert await compter(app) == avant
