"""Second code de connexion exigé de l'équipe des prestations (PRESTATIONS_SECOND_FACTEUR_EXIGE)."""

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from .conftest import jeton

GESTION = "/api/v1/admin/demandes"
TOURNEE = "/api/v1/tournee"


@pytest.fixture
def exige(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app.state.parametres, "second_facteur_exige", True)


async def test_sans_le_reglage_le_mot_de_passe_suffit(client: AsyncClient) -> None:
    assert (await client.get(GESTION, headers=jeton(["prestations:admin"]))).status_code == 200
    assert (await client.get(TOURNEE, headers=jeton(["prestations:terrain"]))).status_code == 200


@pytest.mark.usefixtures("exige")
async def test_l_equipe_doit_s_etre_connectee_avec_le_second_code(client: AsyncClient) -> None:
    for chemin, role in ((GESTION, "prestations:admin"), (TOURNEE, "prestations:terrain")):
        refus = await client.get(chemin, headers=jeton([role]))
        assert refus.status_code == 403
        assert refus.json()["detail"]["code"] == "second_facteur_exige"
        accepte = await client.get(chemin, headers=jeton([role], second_facteur=True))
        assert accepte.status_code == 200, accepte.text
    # L'agent de terrain, même avec son second code, n'entre pas dans la gestion.
    refus = await client.get(GESTION, headers=jeton(["prestations:terrain"], second_facteur=True))
    assert refus.status_code == 403 and refus.json()["detail"] == "Accès réservé"


@pytest.mark.usefixtures("exige")
async def test_la_page_publique_n_est_pas_concernee(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/offre")).status_code == 200
