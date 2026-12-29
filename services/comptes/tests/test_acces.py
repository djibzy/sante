"""Créer son compte ou retrouver son mot de passe avec un code reçu dans Telegram."""

import re
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy import select, update

from comptes import acces, essai, telegram
from comptes.models import (
    AccesTelegram,
    Consentement,
    JournalAudit,
    LiaisonTelegram,
    MessageTelegram,
    Utilisateur,
)

from .conftest import MOT_DE_PASSE, entete, inscrire
from .test_mot_de_passe import FauxSms, demander_code
from .test_second_facteur import activer
from .test_telegram import (
    CHAT,
    FauxBot,
    init_data,
    message,
    recu,
    relier,
)
from .test_telegram import bot as bot
from .test_telegram import sms as sms

ROUTE = "/api/v1/auth/telegram/acces"
NUMERO = "+22376123456"
NOUVEAU = "un-tout-nouveau-mot"


async def demander(client: AsyncClient, telephone: str = "76 12 34 56", **plus: Any) -> dict:  # type: ignore[type-arg]
    reponse = await client.post(ROUTE, json={"telephone": telephone, **plus})
    assert reponse.status_code == 202, reponse.text
    donnees: dict[str, Any] = reponse.json()
    return donnees


async def ouvrir(app: FastAPI, faux: FauxBot, demande: dict[str, Any], chat: int = CHAT) -> str:
    return await recu(app, faux, "/start " + demande["lien"].split("?start=", 1)[1], chat)


async def partager(
    app: FastAPI, faux: FauxBot, telephone: str = NUMERO, chat: int = CHAT, de: int | None = None
) -> str:
    recu_ = message("", chat)
    del recu_["message"]["text"]
    recu_["message"]["contact"] = {
        "phone_number": telephone.lstrip("+"),
        "user_id": chat if de is None else de,
    }
    await telegram.traiter(app.state.sessions, faux, app.state.parametres, recu_)  # type: ignore[arg-type]
    return faux.dernier()


def code_de(texte: str) -> str:
    trouve = re.search(r"Votre code Yasal Santé : (\d{6})", texte)
    assert trouve, texte
    return trouve.group(1)


async def finir(client: AsyncClient, demande: dict[str, Any], code: str, **plus: Any) -> Response:
    return await client.post(
        f"{ROUTE}/mot-de-passe",
        json={"demande": demande["demande"], "code": code, "mot_de_passe": NOUVEAU, **plus},
    )


async def connecter(client: AsyncClient, telephone: str, mot_de_passe: str = NOUVEAU) -> int:
    reponse = await client.post(
        "/api/v1/auth/connexion", json={"telephone": telephone, "mot_de_passe": mot_de_passe}
    )
    return reponse.status_code


NEUF = {"nom": "Awa Traoré", "accepte_conditions": True}


async def test_sans_bot(client: AsyncClient) -> None:
    assert (await client.get(ROUTE)).json() == {"disponible": False, "bot": None}
    assert (await client.post(ROUTE, json={"telephone": "76 12 34 56"})).status_code == 409


async def test_creer_son_compte(app: FastAPI, client: AsyncClient, bot: FauxBot) -> None:  # noqa: F811
    assert (await client.get(ROUTE)).json() == {"disponible": True, "bot": "YasalEssaiBot"}
    demande = await demander(client)
    charge = demande["lien"].split("?start=", 1)[1]
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", charge)  # règle de Telegram
    assert demande["telephone"] == NUMERO
    assert bot.messages == []  # le bot n'écrit pas le premier

    assert await ouvrir(app, bot, demande) == acces.PARTAGER
    assert bot.numeros_demandes == 1
    code = code_de(await partager(app, bot))
    assert bot.boutons == [{"text": "Copier le code", "copy_text": {"text": code}}]

    verifie = await client.post(f"{ROUTE}/code", json={"demande": demande["demande"], "code": code})
    assert verifie.json() == {"nouveau": True, "nom": None, "longueur_min": 8}
    assert (await finir(client, demande, code)).status_code == 422  # ni nom ni accord
    assert (await finir(client, demande, code, nom="Awa Traoré")).status_code == 422
    fait = await finir(client, demande, code, **NEUF)
    assert fait.status_code == 200, fait.text
    compte = fait.json()["utilisateur"]
    assert compte["telephone"] == NUMERO and compte["telephone_verifie"] is True

    etat = (await client.get("/api/v1/auth/telegram", headers=entete(fait.json()))).json()
    assert etat["relie"] and etat["telephone"] == NUMERO
    assert await connecter(client, "76 12 34 56") == 200
    assert (await finir(client, demande, code, **NEUF)).status_code == 410  # une seule fois
    async with app.state.sessions() as session:
        assert await session.scalar(select(Consentement.objet)) == "conditions_utilisation"
        assert "compte.cree" in set(await session.scalars(select(JournalAudit.action)))
        assert "Bienvenue Awa Traoré" in (await session.scalar(select(MessageTelegram.texte)) or "")

    # Oublié ensuite : le code arrive tout de suite, sans rien ouvrir ni partager.
    encore = await demander(client)
    code = code_de(bot.dernier())
    verifie = await client.post(f"{ROUTE}/code", json={"demande": encore["demande"], "code": code})
    assert verifie.json() == {"nouveau": False, "nom": "Awa Traoré", "longueur_min": 8}
    change = await client.post(
        f"{ROUTE}/mot-de-passe",
        json={"demande": encore["demande"], "code": code, "mot_de_passe": "encore-un-autre"},
    )
    assert change.status_code == 200
    assert await connecter(client, "76 12 34 56", "encore-un-autre") == 200
    assert await connecter(client, "76 12 34 56") == 401


async def test_le_numero_doit_etre_le_sien(
    app: FastAPI,
    client: AsyncClient,
    bot: FauxBot,  # noqa: F811
) -> None:
    demande = await demander(client)
    await ouvrir(app, bot, demande)
    assert await partager(app, bot, de=42) == telegram.NUMERO_PAS_LE_VOTRE  # fiche transférée
    assert "+223 65 00 00 00" in await partager(app, bot, "+22365000000")
    refus = await finir(client, demande, "000000", **NEUF)
    assert refus.status_code == 400
    # Sans demande en attente, un numéro partagé n'ouvre rien.
    assert await partager(app, bot, chat=5) == telegram.PAS_RELIE


async def test_compte_existant_jamais_relie(
    app: FastAPI,
    client: AsyncClient,
    bot: FauxBot,  # noqa: F811
) -> None:
    ancien = await inscrire(client)
    demande = await demander(client)
    assert bot.messages == []
    await ouvrir(app, bot, demande)
    code = code_de(await partager(app, bot))
    fait = await finir(client, demande, code)
    assert fait.status_code == 200
    assert fait.json()["utilisateur"]["id"] == ancien["utilisateur"]["id"]
    assert await connecter(client, NUMERO) == 200
    renouvele = await client.post(
        "/api/v1/auth/rafraichir", json={"jeton_rafraichissement": ancien["jeton_rafraichissement"]}
    )
    assert renouvele.status_code == 401  # les autres sessions sont coupées


async def test_reponse_identique_avec_ou_sans_compte(
    app: FastAPI,
    client: AsyncClient,
    bot: FauxBot,  # noqa: F811
) -> None:
    await relier(app, client, bot, await inscrire(client))
    connu, inconnu = await demander(client), await demander(client, "65 00 00 00")
    assert connu.keys() == inconnu.keys()
    refus = [
        (await client.post(f"{ROUTE}/code", json={"demande": d["demande"], "code": "12"}))
        for d in (connu, inconnu)
    ]
    assert {r.status_code for r in refus} == {422}
    bon = code_de(bot.dernier())
    faux = f"{(int(bon) + 1) % 10**6:06d}"
    corps = [
        (await client.post(f"{ROUTE}/code", json={"demande": d["demande"], "code": faux}))
        for d in (connu, inconnu)
    ]
    assert corps[0].status_code == corps[1].status_code == 400
    assert corps[0].json() == corps[1].json()


async def test_numero_telegram_different_un_seul_compte(
    app: FastAPI,
    client: AsyncClient,
    bot: FauxBot,
    sms: FauxSms,  # noqa: F811
) -> None:
    """Compte au 76 12 34 56, Telegram au 65 00 00 00 : les deux numéros ouvrent le même compte."""
    jetons = await inscrire(client)
    await relier(app, client, bot, jetons)
    demande = await demander(client, "65 00 00 00")
    assert await ouvrir(app, bot, demande) == acces.PARTAGER
    code = code_de(await partager(app, bot, "+22365000000"))
    fait = await finir(client, demande, code)
    assert fait.json()["utilisateur"]["id"] == jetons["utilisateur"]["id"]
    assert fait.json()["utilisateur"]["telephone"] == NUMERO
    for telephone in ("76 12 34 56", "65 00 00 00"):
        assert await connecter(client, telephone) == 200
    # Mot de passe oublié avec le numéro Telegram : le code part dans la conversation.
    await demander_code(client, "65 00 00 00")
    assert "votre code est" in bot.dernier() and sms.messages == []
    # Et personne d'autre ne prend ce numéro.
    pris = await client.post(
        "/api/v1/auth/inscription",
        json={
            "telephone": "65 00 00 00",
            "nom": "Autre",
            "mot_de_passe": MOT_DE_PASSE,
            "accepte_conditions": True,
        },
    )
    assert pris.status_code == 409


async def test_numero_note_en_le_confirmant(
    app: FastAPI,
    client: AsyncClient,
    bot: FauxBot,  # noqa: F811
) -> None:
    await relier(app, client, bot, await inscrire(client))
    assert telegram.NUMERO_AUSSI in await partager(app, bot, "+22365000000")
    assert await connecter(client, "65 00 00 00", MOT_DE_PASSE) == 200
    # Le numéro du compte d'un autre n'est jamais noté.
    await inscrire(client, "70 00 00 00", "Moussa Keïta")
    assert telegram.NUMERO_AUSSI not in await partager(app, bot, "+22370000000")


async def test_le_numero_suit_le_telegram_le_plus_recent(
    app: FastAPI,
    client: AsyncClient,
    bot: FauxBot,  # noqa: F811
) -> None:
    """La carte SIM a été rendue puis attribuée à quelqu'un d'autre, qui crée son compte."""
    ancien = await inscrire(client)
    await relier(app, client, bot, ancien)
    await partager(app, bot, "+22365000000")
    demande = await demander(client, "65 00 00 00")
    parti = code_de(bot.dernier())  # vers l'ancienne conversation
    assert await ouvrir(app, bot, demande, chat=222) == acces.PARTAGER
    code = code_de(await partager(app, bot, "+22365000000", chat=222))
    if parti != code:
        assert (await finir(client, demande, parti, **NEUF)).status_code == 400
    fait = await finir(client, demande, code, **NEUF)
    assert fait.json()["utilisateur"]["id"] != ancien["utilisateur"]["id"]
    assert await connecter(client, "76 12 34 56", MOT_DE_PASSE) == 200  # l'ancien compte reste


async def test_equipe_et_autre_telegram_refuses(
    app: FastAPI,
    client: AsyncClient,
    bot: FauxBot,  # noqa: F811
) -> None:
    jetons = await inscrire(client)
    async with app.state.sessions() as session:
        await session.execute(update(Utilisateur).values(roles=["admin"]))
        await session.commit()
    demande = await demander(client)
    await ouvrir(app, bot, demande)
    assert await partager(app, bot) == acces.AUTRE_TELEGRAM
    # Relié, le même compte de l'équipe reçoit son code ; douze caractères au moins.
    await relier(app, client, bot, jetons)
    demande = await demander(client)
    code = code_de(bot.dernier())
    verifie = await client.post(f"{ROUTE}/code", json={"demande": demande["demande"], "code": code})
    assert verifie.json()["longueur_min"] == 12
    court = await client.post(
        f"{ROUTE}/mot-de-passe",
        json={"demande": demande["demande"], "code": code, "mot_de_passe": "huit-car"},
    )
    assert court.status_code == 422


async def test_autre_telegram_que_celui_du_compte(
    app: FastAPI,
    client: AsyncClient,
    bot: FauxBot,  # noqa: F811
) -> None:
    """Compte relié ailleurs : le numéro seul ne le fait pas changer de mains."""
    await relier(app, client, bot, await inscrire(client))
    demande = await demander(client)
    assert await ouvrir(app, bot, demande, chat=333) == acces.PARTAGER
    assert await partager(app, bot, chat=333) == acces.AUTRE_TELEGRAM


async def test_code_faux_cinq_fois(app: FastAPI, client: AsyncClient, bot: FauxBot) -> None:  # noqa: F811
    demande = await demander(client)
    await ouvrir(app, bot, demande)
    code = code_de(await partager(app, bot))
    faux = f"{(int(code) + 1) % 10**6:06d}"
    for _ in range(5):
        assert (await finir(client, demande, faux, **NEUF)).status_code == 400
    assert (await finir(client, demande, code, **NEUF)).status_code == 400
    # Le lien redonne un code, trois au plus pour une même demande.
    code = code_de(await ouvrir(app, bot, demande))
    code = code_de(await ouvrir(app, bot, demande))
    assert await ouvrir(app, bot, demande) == acces.TROP_DE_CODES
    assert (await finir(client, demande, code, **NEUF)).status_code == 200


async def test_demande_expiree_ou_trop_nombreuses(
    app: FastAPI,
    client: AsyncClient,
    bot: FauxBot,  # noqa: F811
) -> None:
    demande = await demander(client)
    async with app.state.sessions() as session:
        passe = datetime.now(UTC) - timedelta(minutes=1)
        await session.execute(update(AccesTelegram).values(expire_le=passe))
        await session.commit()
    assert await ouvrir(app, bot, demande) == acces.EXPIRE
    assert (await finir(client, demande, "123456", **NEUF)).status_code == 410
    assert await recu(app, bot, "/start acces-nimportequoi") == acces.EXPIRE
    for _ in range(acces.DEMANDES_PAR_HEURE - 1):
        await demander(client)
    assert (await client.post(ROUTE, json={"telephone": NUMERO})).status_code == 429
    assert (await client.post(ROUTE, json={"telephone": "12"})).status_code == 422


async def test_pas_plus_de_trois_codes_d_office_par_heure(
    app: FastAPI,
    client: AsyncClient,
    bot: FauxBot,  # noqa: F811
) -> None:
    await relier(app, client, bot, await inscrire(client))
    avant = len(bot.messages)
    for _ in range(5):
        await demander(client)
    assert len(bot.messages) - avant == 3


async def test_dans_la_mini_app(app: FastAPI, client: AsyncClient, bot: FauxBot) -> None:  # noqa: F811
    """Le bot écrit tout de suite dans la conversation ; la mini-app rouverte la retrouve."""
    app.state.parametres.telegram_mini_app_formation = "https://formation.exemple.ml/telegram"
    signees = init_data()
    await demander(client, init_data=signees, espace="formation")
    assert bot.dernier() == acces.PARTAGER
    vide = await client.post(f"{ROUTE}/reprise", json={"init_data": signees})
    assert vide.status_code == 200 and vide.json() is None
    code = code_de(await partager(app, bot))
    assert bot.boutons[-1]["web_app"]["url"] == "https://formation.exemple.ml/telegram"
    reprise = (await client.post(f"{ROUTE}/reprise", json={"init_data": signees})).json()
    assert reprise["telephone"] == NUMERO
    assert (await finir(client, reprise, code, **NEUF)).status_code == 200
    ouverte = await client.post("/api/v1/auth/telegram/mini-app", json={"init_data": signees})
    assert ouverte.status_code == 200
    faux = await client.post(ROUTE, json={"telephone": NUMERO, "init_data": "user=1&hash=0"})
    assert faux.status_code == 401


async def test_mode_test_n_ouvre_rien(app: FastAPI, client: AsyncClient, bot: FauxBot) -> None:  # noqa: F811
    await relier(app, client, bot, await inscrire(client))
    async with app.state.sessions() as session:
        await session.execute(update(Utilisateur).values(roles=["admin"]))
        await session.commit()
        await essai.passer(session, CHAT, "etudiant1")
    demande = await demander(client, "65 00 00 00")
    assert await ouvrir(app, bot, demande) == acces.EN_ESSAI
    assert telegram.NUMERO_AUSSI not in await partager(app, bot, "+22365000000")


async def test_suppression_oublie_le_numero(
    app: FastAPI,
    client: AsyncClient,
    bot: FauxBot,  # noqa: F811
) -> None:
    demande = await demander(client)
    await ouvrir(app, bot, demande)
    fait = await finir(client, demande, code_de(await partager(app, bot)), **NEUF)
    donnees = await client.get("/api/v1/auth/mes-donnees", headers=entete(fait.json()))
    assert donnees.json()["telegram"]["telephone"] == NUMERO
    supprime = await client.post(
        "/api/v1/auth/suppression", headers=entete(fait.json()), json={"mot_de_passe": NOUVEAU}
    )
    assert supprime.status_code == 204
    async with app.state.sessions() as session:
        assert await session.scalar(select(AccesTelegram)) is None
        assert await session.scalar(select(LiaisonTelegram)) is None


async def test_le_second_code_reste_demande(
    app: FastAPI, client: AsyncClient, bot: FauxBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    telephone, _ = await activer(client, monkeypatch, await inscrire(client))
    demande = await demander(client)
    await ouvrir(app, bot, demande)
    code = code_de(await partager(app, bot))
    manque = await finir(client, demande, code)
    assert manque.status_code == 401
    assert manque.json()["detail"]["code"] == "second_facteur_requis"
    faux = await finir(client, demande, code, second_facteur=telephone.faux())
    assert faux.json()["detail"]["code"] == "second_facteur_invalide"
    fait = await finir(client, demande, code, second_facteur=telephone.code())
    assert fait.status_code == 200
