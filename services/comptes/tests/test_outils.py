import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from comptes.models import JournalAudit
from comptes.outils import changer_role, code_de_secours

from .conftest import MOT_DE_PASSE, URL, inscrire


async def test_attribuer_puis_retirer_un_role(client: AsyncClient) -> None:
    await inscrire(client, telephone="76 12 34 56", nom="Awa Traoré")

    assert await changer_role("76123456", "boutique:admin", database_url=URL) == ["boutique:admin"]
    connexion = await client.post(
        "/api/v1/auth/connexion", json={"telephone": "76 12 34 56", "mot_de_passe": MOT_DE_PASSE}
    )
    assert connexion.json()["utilisateur"]["roles"] == ["boutique:admin"]

    assert await changer_role("+22376123456", "boutique:pro", database_url=URL) == [
        "boutique:admin",
        "boutique:pro",
    ]
    assert await changer_role("76 12 34 56", "boutique:admin", retirer=True, database_url=URL) == [
        "boutique:pro"
    ]


async def test_roles_des_prestations(client: AsyncClient) -> None:
    await inscrire(client, telephone="76 12 34 57", nom="Moussa Konaté")
    assert await changer_role("76 12 34 57", "prestations:terrain", database_url=URL) == [
        "prestations:terrain"
    ]
    assert await changer_role("76 12 34 57", "prestations:admin", database_url=URL) == [
        "prestations:terrain",
        "prestations:admin",
    ]


async def test_role_du_proprietaire_de_campagnes(client: AsyncClient) -> None:
    """Le seul rôle de Campagnes donné ici ; les autres sont des habilitations du service."""
    await inscrire(client, telephone="76 12 34 58", nom="Fatoumata Sangaré")
    assert await changer_role("76 12 34 58", "campagnes:proprietaire", database_url=URL) == [
        "campagnes:proprietaire"
    ]
    connexion = await client.post(
        "/api/v1/auth/connexion", json={"telephone": "76 12 34 58", "mot_de_passe": MOT_DE_PASSE}
    )
    entetes = {"Authorization": f"Bearer {connexion.json()['jeton_acces']}"}
    # Il lit l'annuaire des bénévoles : mot de passe de l'équipe, 12 caractères au moins.
    court = await client.post(
        "/api/v1/auth/mot-de-passe",
        json={"actuel": MOT_DE_PASSE, "nouveau": "court-1234"},
        headers=entetes,
    )
    assert court.status_code == 422 and "12 caractères" in court.json()["detail"]
    with pytest.raises(ValueError, match="Rôle inconnu"):
        await changer_role("76 12 34 58", "campagnes:direction", database_url=URL)


async def test_role_inconnu_ou_compte_absent(client: AsyncClient) -> None:
    with pytest.raises(ValueError, match="Rôle inconnu"):
        await changer_role("76 12 34 56", "boutique:admn", database_url=URL)
    with pytest.raises(LookupError):
        await changer_role("76 99 99 99", "boutique:pro", database_url=URL)


async def test_code_de_secours_sans_sms(app: FastAPI, client: AsyncClient) -> None:
    """Sans compte SMS, un mot de passe oublié a une issue : l'exploitant crée un code et le
    lit à la personne, qui choisit son nouveau mot de passe."""
    await inscrire(client, telephone="76 12 34 60", nom="Oumou Keïta")
    code = await code_de_secours("76 12 34 60", database_url=URL)
    assert len(code) == 6 and code.isdigit()

    corps = {"telephone": "76 12 34 60", "mot_de_passe": "un-nouveau-mot-de-passe"}
    faux = "000000" if code != "000000" else "111111"
    assert (
        await client.post("/api/v1/auth/reinitialisation", json={**corps, "code": faux})
    ).status_code == 400
    change = await client.post("/api/v1/auth/reinitialisation", json={**corps, "code": code})
    assert change.status_code == 200, change.text
    # Le code ne sert qu'une fois ; l'ancien mot de passe ne vaut plus.
    assert (
        await client.post("/api/v1/auth/reinitialisation", json={**corps, "code": code})
    ).status_code == 400
    for mot_de_passe, attendu in ((MOT_DE_PASSE, 401), ("un-nouveau-mot-de-passe", 200)):
        connexion = await client.post(
            "/api/v1/auth/connexion",
            json={"telephone": "76 12 34 60", "mot_de_passe": mot_de_passe},
        )
        assert connexion.status_code == attendu
    async with app.state.sessions() as session:
        actions = list(await session.scalars(select(JournalAudit.action)))
    assert "mot_de_passe.code_de_secours" in actions

    with pytest.raises(LookupError, match="Aucun compte actif"):
        await code_de_secours("76 99 99 99", database_url=URL)
