"""Mode test : le propriétaire prend la place d'un étudiant, d'un professionnel… et revient."""

from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select, update

from comptes import essai, telegram
from comptes.models import CompteEssai, LiaisonTelegram, Utilisateur

from .conftest import inscrire
from .test_mot_de_passe import FauxSms, demander_code
from .test_telegram import CHAT, FauxBot, bot, init_data, recu, relier, sms

__all__ = ["bot", "sms"]


class BotEssai(FauxBot):
    async def appeler(self, methode: str, **donnees: Any) -> None:
        return None


@pytest.fixture
def robot(app: FastAPI, bot: FauxBot) -> BotEssai:  # noqa: F811
    faux = BotEssai()
    app.state.telegram = faux
    app.state.parametres.telegram_mini_app_formation = "https://formation.exemple.ml/telegram"
    app.state.parametres.telegram_site_professionnels = "https://professionnels.exemple.ml"
    return faux


async def appuyer(app: FastAPI, robot: BotEssai, mode: str, chat_id: int = CHAT) -> None:
    appui = {"id": "1", "from": {"id": chat_id}, "data": f"essai:{mode}"}
    await telegram.traiter(
        app.state.sessions,
        robot,  # type: ignore[arg-type]
        app.state.parametres,
        {"update_id": 1, "callback_query": appui},
    )


async def proprietaire(app: FastAPI, client: AsyncClient, robot: BotEssai) -> dict[str, Any]:
    jetons = await inscrire(client)
    async with app.state.sessions() as session:
        await session.execute(update(Utilisateur).values(roles=["admin"]))
        await session.commit()
    await relier(app, client, robot, jetons)
    return jetons


async def compte_relie(app: FastAPI, chat_id: int = CHAT) -> Utilisateur:
    async with app.state.sessions() as session:
        compte = await session.scalar(
            select(Utilisateur)
            .join(LiaisonTelegram, LiaisonTelegram.utilisateur_id == Utilisateur.id)
            .where(LiaisonTelegram.chat_id == chat_id)
        )
    assert compte is not None
    return compte  # type: ignore[no-any-return]


async def ouvrir(client: AsyncClient) -> Any:
    corps = {"init_data": init_data()}
    return await client.post("/api/v1/auth/telegram/mini-app", json=corps)


async def test_reserve_aux_administrateurs(
    app: FastAPI, client: AsyncClient, robot: BotEssai
) -> None:
    # Ni relié, ni administrateur : la commande n'existe pas, et un bouton forgé ne fait rien.
    assert await recu(app, robot, "/test") == telegram.AIDE
    await appuyer(app, robot, "etudiant1")
    awa = await inscrire(client)
    await relier(app, client, robot, awa)
    assert await recu(app, robot, "/test") == telegram.AIDE
    await appuyer(app, robot, "etudiant1")
    assert str((await compte_relie(app)).id) == awa["utilisateur"]["id"]
    async with app.state.sessions() as session:
        assert (await session.scalars(select(CompteEssai))).all() == []


async def test_etudiant_puis_retour(app: FastAPI, client: AsyncClient, robot: BotEssai) -> None:
    moi = await proprietaire(app, client, robot)
    assert "Administrateur" in await recu(app, robot, "/test")
    assert [b["callback_data"] for b in robot.boutons] == [f"essai:{m}" for m in essai.MODES]
    # Le compte de l'équipe ne s'ouvre pas sans mot de passe dans la mini-app.
    assert (await ouvrir(client)).status_code == 401

    await appuyer(app, robot, "etudiant2")
    etudiant = await compte_relie(app)
    assert (etudiant.nom, etudiant.roles) == ("Test Étudiant, 2e année", [])
    assert all("web_app" in b for b in robot.boutons) and len(robot.boutons) == 2
    ouverture = await ouvrir(client)
    assert ouverture.json()["utilisateur"]["id"] == str(etudiant.id)

    # Un autre mode : la session du précédent est fermée, la mini-app ouvre le bon compte.
    await appuyer(app, robot, "etudiant3")
    ancien = {"jeton_rafraichissement": ouverture.json()["jeton_rafraichissement"]}
    client.cookies.clear()
    assert (await client.post("/api/v1/auth/rafraichir", json=ancien)).status_code == 401
    assert (await ouvrir(client)).json()["utilisateur"]["nom"] == "Test Étudiant, 3e année"

    # Le même mode retrouve le même compte, avec ce qu'il a déjà fait.
    await appuyer(app, robot, "etudiant2")
    assert (await compte_relie(app)).id == etudiant.id

    assert "2e année" in await recu(app, robot, "/test")
    assert robot.boutons[0]["callback_data"] == "essai:fin"
    await appuyer(app, robot, "fin")
    assert str((await compte_relie(app)).id) == moi["utilisateur"]["id"]
    # Les sessions du propriétaire n'ont pas bougé.
    client.cookies.clear()
    mien = {"jeton_rafraichissement": moi["jeton_rafraichissement"]}
    assert (await client.post("/api/v1/auth/rafraichir", json=mien)).status_code == 200


async def test_professionnel_recoit_son_code_ici(
    app: FastAPI,
    client: AsyncClient,
    robot: BotEssai,
    sms: FauxSms,  # noqa: F811
) -> None:
    await proprietaire(app, client, robot)
    await appuyer(app, robot, "professionnel")
    pro = await compte_relie(app)
    assert pro.telephone in essai.NUMEROS and "202-555-01" in robot.dernier()
    assert robot.boutons[0]["url"] == "https://professionnels.exemple.ml/mot-de-passe-oublie"
    await demander_code(client, pro.telephone)
    assert "votre code est" in robot.dernier()
    assert sms.messages == []


async def test_plus_administrateur_plus_de_mode(
    app: FastAPI, client: AsyncClient, robot: BotEssai
) -> None:
    await proprietaire(app, client, robot)
    await appuyer(app, robot, "standard")
    async with app.state.sessions() as session:
        await session.execute(update(Utilisateur).values(roles=[]))
        await session.commit()
    assert await recu(app, robot, "/test") == telegram.AIDE
    await appuyer(app, robot, "fin")
    assert (await compte_relie(app)).nom == "Test Utilisateur standard"


async def test_un_mode_inconnu_ne_change_rien(
    app: FastAPI, client: AsyncClient, robot: BotEssai
) -> None:
    moi = await proprietaire(app, client, robot)
    await appuyer(app, robot, "admin")
    assert str((await compte_relie(app)).id) == moi["utilisateur"]["id"]
