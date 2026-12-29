"""« Voir comme » : réservé aux gestionnaires, au serveur, et sans clé pour les vraies données."""

from typing import Any

import jwt
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select, update

from comptes.models import JournalAudit, Utilisateur
from socle.personnages import OUTILS, PERSONNAGES, personnage
from socle.simulation import AUDIENCE

from .conftest import entete, inscrire

CHEMIN = "/api/v1/auth/simulation"
ACHETEUR = {"outil": "marche", "personnage": "acheteur"}


async def avec_roles(app: FastAPI, client: AsyncClient, *roles: str) -> dict[str, str]:
    jetons = await inscrire(client)
    async with app.state.sessions() as session:
        await session.execute(update(Utilisateur).values(roles=list(roles)))
        await session.commit()
    return entete(jetons)


async def test_l_administrateur_prend_un_personnage(app: FastAPI, client: AsyncClient) -> None:
    admin = await avec_roles(app, client, "admin")
    outils = (await client.get(CHEMIN, headers=admin)).json()
    assert [o["cle"] for o in outils] == [o.cle for o in OUTILS]
    assert sum(len(o["personnages"]) for o in outils) == len(PERSONNAGES)

    reponse = await client.post(CHEMIN, headers=admin, json=ACHETEUR)
    assert reponse.status_code == 200, reponse.text
    ouverte = reponse.json()
    acheteur = personnage("marche", "acheteur")
    assert acheteur is not None and ouverte["utilisateur"]["nom"] == acheteur.nom
    contenu: dict[str, Any] = jwt.decode(
        ouverte["jeton_acces"], options={"verify_signature": False}
    )
    assert contenu["aud"] == AUDIENCE and contenu["sub"] == str(acheteur.id)
    # Rien du compte réel dans le jeton.
    assert "Awa Traoré" not in str(contenu) and "+22376123456" not in str(contenu)

    async with app.state.sessions() as session:
        ligne = await session.scalar(
            select(JournalAudit).where(JournalAudit.action == "simulation.ouverte")
        )
        assert ligne is not None and ligne.details == ACHETEUR


async def test_le_jeton_n_ouvre_aucune_vraie_route(app: FastAPI, client: AsyncClient) -> None:
    admin = await avec_roles(app, client, "admin")
    gestion = {"outil": "marche", "personnage": "equipe"}
    jeton = (await client.post(CHEMIN, headers=admin, json=gestion)).json()["jeton_acces"]
    faux = {"Authorization": f"Bearer {jeton}"}
    for methode, chemin in (("GET", "/api/v1/auth/moi"), ("GET", CHEMIN), ("POST", CHEMIN)):
        reponse = await client.request(methode, chemin, headers=faux, json=ACHETEUR)
        assert reponse.status_code == 404, chemin  # Comptes n'a pas de copie d'essai


async def test_un_visiteur_n_a_pas_de_compte(app: FastAPI, client: AsyncClient) -> None:
    admin = await avec_roles(app, client, "admin")
    visiteur = {"outil": "accueil", "personnage": "visiteur"}
    reponse = await client.post(CHEMIN, headers=admin, json=visiteur)
    assert reponse.status_code == 200 and reponse.json()["utilisateur"] is None


@pytest.mark.parametrize("roles", [(), ("marche:relecteur",), ("comptes:aide",)])
async def test_ferme_aux_autres(app: FastAPI, client: AsyncClient, roles: tuple[str, ...]) -> None:
    lui = await avec_roles(app, client, *roles)
    assert (await client.get(CHEMIN, headers=lui)).status_code == 403
    assert (await client.post(CHEMIN, headers=lui, json=ACHETEUR)).status_code == 403
    assert (await client.get(CHEMIN)).status_code == 401
    assert (await client.post(CHEMIN, json=ACHETEUR)).status_code == 401


async def test_le_gestionnaire_d_un_outil_reste_chez_lui(app: FastAPI, client: AsyncClient) -> None:
    lui = await avec_roles(app, client, "marche:admin")
    assert [o["cle"] for o in (await client.get(CHEMIN, headers=lui)).json()] == ["marche"]
    assert (await client.post(CHEMIN, headers=lui, json=ACHETEUR)).status_code == 200
    ailleurs = {"outil": "campagnes", "personnage": "direction"}
    assert (await client.post(CHEMIN, headers=lui, json=ailleurs)).status_code == 403
    inconnu = {"outil": "marche", "personnage": "personne"}
    assert (await client.post(CHEMIN, headers=lui, json=inconnu)).status_code == 404
    # Un rôle retiré ferme la simulation tout de suite, même avec l'ancien jeton.
    async with app.state.sessions() as session:
        await session.execute(update(Utilisateur).values(roles=[]))
        await session.commit()
    assert (await client.post(CHEMIN, headers=lui, json=ACHETEUR)).status_code == 403
