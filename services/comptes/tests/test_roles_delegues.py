"""Rôles d'équipe donnés depuis un service (l'espace équipe de la boutique) : seulement ceux de
ce service, à un compte qui existe, avec la clé partagée, et tracés."""

from typing import Any
from uuid import uuid4

from fastapi import FastAPI
from httpx import AsyncClient, Response
from pydantic import SecretStr
from sqlalchemy import select, update

from comptes.models import JournalAudit, Utilisateur

from .conftest import inscrire

CLE = "cle-partagee-entre-services"
GERANT = str(uuid4())


async def changer(
    client: AsyncClient, role: str, *, retirer: bool = False, cle: str = CLE, **autres: Any
) -> Response:
    corps = {
        "source": "boutique",
        "telephone": "76 12 34 56",
        "role": role,
        "retirer": retirer,
        "demande_par": GERANT,
        **autres,
    }
    return await client.post("/interne/v1/roles", json=corps, headers={"X-Cle-Service": cle})


async def test_la_boutique_donne_et_retire_ses_roles(app: FastAPI, client: AsyncClient) -> None:
    assert (await changer(client, "boutique:partenaire", cle="")).status_code == 403
    app.state.parametres.cle_services = SecretStr(CLE)

    sans_compte = await changer(client, "boutique:partenaire")
    assert sans_compte.status_code == 404
    assert "crée d'abord son compte" in sans_compte.json()["detail"]

    compte = (await inscrire(client))["utilisateur"]
    donne = await changer(client, "boutique:partenaire")
    assert donne.status_code == 200, donne.text
    assert donne.json() == {
        "compte_id": compte["id"],
        "nom": "Awa Traoré",
        "telephone": "+22376123456",
        "roles": ["boutique:partenaire"],
        "numero_verifie": False,
    }
    assert (await changer(client, "boutique:partenaire")).json()["roles"] == [
        "boutique:partenaire"
    ]  # pas de doublon
    assert (await changer(client, "boutique:atelier")).json()["roles"] == [
        "boutique:partenaire",
        "boutique:atelier",
    ]
    retire = await changer(client, "boutique:partenaire", retirer=True)
    assert retire.json()["roles"] == ["boutique:atelier"]

    async with app.state.sessions() as session:
        traces = (
            await session.scalars(
                select(JournalAudit)
                .where(JournalAudit.action.like("utilisateur.role_%"))
                .order_by(JournalAudit.cree_le)
            )
        ).all()
    assert [(t.action, t.details["role"], str(t.acteur_id)) for t in traces] == [
        ("utilisateur.role_attribue", "boutique:partenaire", GERANT),
        ("utilisateur.role_attribue", "boutique:atelier", GERANT),
        ("utilisateur.role_retire", "boutique:partenaire", GERANT),
    ]


async def test_jamais_un_role_d_ailleurs(app: FastAPI, client: AsyncClient) -> None:
    app.state.parametres.cle_services = SecretStr(CLE)
    await inscrire(client)
    for role in ("admin", "prestations:admin", "campagnes:proprietaire", "boutique:pro"):
        assert (await changer(client, role)).status_code == 403
    assert (await changer(client, "boutique:admin", source="campagnes")).status_code == 403
    assert (await changer(client, "boutique:admin", telephone="12")).status_code == 422


async def test_formation_ne_donne_que_ses_roles(app: FastAPI, client: AsyncClient) -> None:
    app.state.parametres.cle_services = SecretStr(CLE)
    await inscrire(client)
    donne = await changer(client, "formation:relecteur", source="formation")
    assert donne.json()["roles"] == ["formation:relecteur"]
    for role in ("admin", "boutique:admin"):
        assert (await changer(client, role, source="formation")).status_code == 403
    assert (await changer(client, "formation:admin")).status_code == 403  # depuis la boutique


async def test_professionnels_ne_donne_que_ses_roles(app: FastAPI, client: AsyncClient) -> None:
    app.state.parametres.cle_services = SecretStr(CLE)
    await inscrire(client)
    donne = await changer(client, "professionnels:moderateur", source="professionnels")
    assert donne.json()["roles"] == ["professionnels:moderateur"]
    for role in ("admin", "formation:relecteur"):
        assert (await changer(client, role, source="professionnels")).status_code == 403


async def test_prestations_ne_donne_que_ses_roles(app: FastAPI, client: AsyncClient) -> None:
    app.state.parametres.cle_services = SecretStr(CLE)
    await inscrire(client)
    donne = await changer(client, "prestations:terrain", source="prestations")
    assert donne.json()["roles"] == ["prestations:terrain"]
    for role in ("admin", "boutique:admin", "annuaire:admin"):
        assert (await changer(client, role, source="prestations")).status_code == 403


async def test_prix_professionnel_d_un_diplome_verifie(app: FastAPI, client: AsyncClient) -> None:
    compte = (await inscrire(client))["utilisateur"]["id"]

    async def prix(accorder: bool, cle: str = CLE, source: str = "professionnels") -> Response:
        corps = {
            "source": source,
            "comptes": [compte, str(uuid4())],  # un compte inconnu est ignoré
            "accorder": accorder,
            "demande_par": compte,
        }
        return await client.post(
            "/interne/v1/prix-professionnel", json=corps, headers={"X-Cle-Service": cle}
        )

    assert (await prix(True)).status_code == 403  # aucune clé réglée
    app.state.parametres.cle_services = SecretStr(CLE)
    assert (await prix(True, cle="autre")).status_code == 403
    assert (await prix(True, source="marche")).status_code == 422
    assert (await prix(True)).json() == {"changes": 1}
    assert (await prix(True)).json() == {"changes": 0}  # déjà accordé
    autre = await changer(client, "boutique:partenaire")
    assert autre.json()["roles"] == ["boutique:pro", "boutique:partenaire"]
    assert (await prix(False)).json() == {"changes": 1}
    apres = await changer(client, "boutique:partenaire", retirer=True)
    assert apres.json()["roles"] == []

    async with app.state.sessions() as session:
        traces = (
            await session.scalars(
                select(JournalAudit)
                .where(JournalAudit.details["role"].as_string() == "boutique:pro")
                .order_by(JournalAudit.cree_le)
            )
        ).all()
    assert [(t.action, t.details["par"]) for t in traces] == [
        ("utilisateur.role_attribue", "professionnels"),
        ("utilisateur.role_retire", "professionnels"),
    ]


async def test_lister_l_equipe_d_un_service(app: FastAPI, client: AsyncClient) -> None:
    """Pour connaître aussi les personnes nommées par une commande du serveur."""
    chemin = "/interne/v1/roles?source=boutique"
    assert (await client.get(chemin, headers={"X-Cle-Service": CLE})).status_code == 403
    app.state.parametres.cle_services = SecretStr(CLE)
    compte = (await inscrire(client))["utilisateur"]
    entetes = {"X-Cle-Service": CLE}
    assert (await client.get(chemin, headers=entetes)).json() == []
    async with app.state.sessions() as session:
        await session.execute(
            update(Utilisateur).values(roles=["admin", "boutique:atelier", "formation:admin"])
        )
        await session.commit()
    # Seulement les rôles de ce service.
    assert (await client.get(chemin, headers=entetes)).json() == [
        {
            "compte_id": compte["id"],
            "nom": "Awa Traoré",
            "telephone": "+22376123456",
            "roles": ["boutique:atelier"],
            "numero_verifie": False,
        }
    ]
    inconnu = await client.get("/interne/v1/roles?source=ailleurs", headers=entetes)
    assert inconnu.json() == []
