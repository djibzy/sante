"""Second code de connexion exigé de l'équipe Bibou (BOUTIQUE_SECOND_FACTEUR_EXIGE)."""

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from .conftest import jeton

GESTION = "/api/v1/admin/commandes"
ATELIER = "/api/v1/atelier/ordres"


@pytest.fixture
def exige(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app.state.parametres, "second_facteur_exige", True)


async def test_sans_le_reglage_le_mot_de_passe_suffit(client: AsyncClient) -> None:
    assert (await client.get(GESTION, headers=jeton(["boutique:admin"]))).status_code == 200
    assert (await client.get(ATELIER, headers=jeton(["boutique:atelier"]))).status_code == 200


@pytest.mark.usefixtures("exige")
async def test_l_equipe_doit_s_etre_connectee_avec_le_second_code(client: AsyncClient) -> None:
    for chemin, role in ((GESTION, "boutique:admin"), (ATELIER, "boutique:atelier")):
        refus = await client.get(chemin, headers=jeton([role]))
        assert refus.status_code == 403
        # L'interface reconnaît ce refus et propose d'activer le second code.
        assert refus.json()["detail"]["code"] == "second_facteur_exige"
        assert "« Mon compte »" in refus.json()["detail"]["message"]
        accepte = await client.get(chemin, headers=jeton([role], second_facteur=True))
        assert accepte.status_code == 200, accepte.text
    # L'administrateur du socle aussi.
    assert (await client.get(GESTION, headers=jeton(["admin"]))).status_code == 403


@pytest.mark.usefixtures("exige")
async def test_les_clients_ne_sont_pas_concernes(client: AsyncClient) -> None:
    # Un client, même professionnel, garde ses écrans avec le seul mot de passe.
    client_pro = jeton(["boutique:pro"], nom="Dr Coulibaly")
    assert (await client.get("/api/v1/mes-donnees", headers=client_pro)).status_code == 200
    assert (await client.get("/api/v1/rayons")).status_code == 200
    # Sans rôle d'équipe, le refus reste « accès réservé », avec ou sans second code.
    refus = await client.get(GESTION, headers=jeton(second_facteur=True))
    assert refus.status_code == 403 and refus.json()["detail"] == "Accès réservé"
