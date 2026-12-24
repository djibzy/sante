"""Le bot dans les groupes : muet, sauf ce que Formation lui demande ou ce qui la concerne."""

from typing import Any
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import select

from comptes import groupes, telegram
from comptes.models import GroupeTelegram, LiaisonTelegram

from .conftest import inscrire
from .test_telegram import CHAT, JETON, relier

GROUPE = -100500
CLE = {"X-Cle-Service": "cle-des-services"}


class BotDeGroupe:
    """Telegram imité, avec toutes ses méthodes."""

    def __init__(self) -> None:
        self.appels: list[tuple[str, dict[str, Any]]] = []
        self.messages: list[tuple[int, str]] = []
        self.role = "member"
        self.sujet: int | None = None
        self.refus: set[str] = set()

    async def envoyer(
        self, chat_id: int, texte: str, bouton: Any = None, sujet: int | None = None
    ) -> None:
        self.messages.append((chat_id, texte))
        self.sujet = sujet

    async def demander_numero(self, chat_id: int, texte: str) -> None:
        self.messages.append((chat_id, texte))

    async def appeler(self, methode: str, **donnees: Any) -> Any:
        if methode in self.refus:
            raise telegram.ErreurTelegram(methode, "400 not enough rights")
        self.appels.append((methode, donnees))
        if methode == "getChatMember":
            moi = donnees["user_id"] == 123456
            droits = {"can_invite_users": True, "can_restrict_members": True}
            return {"status": "administrator", **droits} if moi else {"status": self.role}
        return {
            "sendMessage": {"message_id": 77},
            "getChat": {"permissions": {"can_send_messages": True, "can_send_polls": False}},
            "getChatMemberCount": 42,
            "createChatInviteLink": {"invite_link": "https://t.me/+Essai123"},
        }.get(methode, True)

    def dernier(self) -> str:
        return self.messages[-1][1]

    def methodes(self) -> list[str]:
        return [m for m, _ in self.appels]


class Formation:
    """Le service Formation imité : ce qu'il reçoit, ce qu'il répond."""

    def __init__(self) -> None:
        self.recus: list[dict[str, Any]] = []
        self.reponse = groupes.ReponseProduit(accepter=True, texte="Bien reçu")
        self.en_panne = False

    async def __call__(self, parametres: Any, corps: dict[str, Any]) -> groupes.ReponseProduit:
        if self.en_panne:
            raise httpx.ConnectError("panne")
        self.recus.append(corps)
        return self.reponse


@pytest.fixture
def bot(app: FastAPI) -> BotDeGroupe:
    faux = BotDeGroupe()
    app.state.telegram = faux
    app.state.parametres.telegram_jeton = SecretStr(JETON)
    app.state.parametres.telegram_bot = "YasalEssaiBot"
    app.state.parametres.cle_services = SecretStr(CLE["X-Cle-Service"])
    return faux


@pytest.fixture
def formation(monkeypatch: pytest.MonkeyPatch) -> Formation:
    faux = Formation()
    monkeypatch.setattr(groupes, "transmettre", faux)
    return faux


async def recevoir(app: FastAPI, bot: BotDeGroupe, **contenu: Any) -> None:
    await telegram.traiter(
        app.state.sessions,
        bot,  # type: ignore[arg-type]
        app.state.parametres,
        {"update_id": 1, **contenu},
    )


def dans_le_groupe(texte: str, **autres: Any) -> dict[str, Any]:
    chat = {"id": GROUPE, "type": "supergroup", "title": "Staffs 1re année"}
    return {"chat": chat, "from": {"id": CHAT, "first_name": "Awa"}, "text": texte, **autres}


async def groupe_relie(app: FastAPI, bot: BotDeGroupe, formation: Formation) -> str:
    await recevoir(app, bot, message=dans_le_groupe("/start@YasalEssaiBot CODE12"))
    identifiant: str = formation.recus[-1]["groupe_id"]
    return identifiant


async def agir(client: AsyncClient, groupe: str, attendu: int = 200, **demande: Any) -> Any:
    reponse = await client.post(
        f"/interne/v1/telegram/groupes/{groupe}/actions",
        headers=CLE,
        json={"source": "formation", **demande},
    )
    assert reponse.status_code == attendu, reponse.text
    return reponse.json()


async def test_muet_dans_un_groupe(app: FastAPI, bot: BotDeGroupe, formation: Formation) -> None:
    for texte in ("bonjour", "/aide", "/start", "/delier", "/start@AutreBot CODE12"):
        await recevoir(app, bot, message=dans_le_groupe(texte))
    assert bot.messages == [] and bot.appels == [] and formation.recus == []


async def test_relier_un_groupe(app: FastAPI, bot: BotDeGroupe, formation: Formation) -> None:
    formation.reponse = groupes.ReponseProduit(texte="Ce code ne marche plus")
    await groupe_relie(app, bot, formation)
    async with app.state.sessions() as session:
        assert await session.scalar(select(GroupeTelegram)) is None  # rien n'est gardé

    formation.reponse = groupes.ReponseProduit(accepter=True, texte="Bienvenue aux staffs")
    premier = await groupe_relie(app, bot, formation)
    assert formation.recus[-1] | {"groupe_id": ""} == {
        "type": "relier", "groupe_id": "", "titre": "Staffs 1re année", "code": "CODE12",
    }  # fmt: skip
    assert bot.messages[-1] == (GROUPE, "Bienvenue aux staffs")
    assert await groupe_relie(app, bot, formation) == premier  # le même groupe garde sa fiche

    # Un petit groupe devenu grand change de numéro.
    await recevoir(app, bot, message=dans_le_groupe("", migrate_to_chat_id=-100999))
    async with app.state.sessions() as session:
        assert list(await session.scalars(select(GroupeTelegram.chat_id))) == [-100999]


async def test_groupe_a_sujets(
    app: FastAPI, client: AsyncClient, bot: BotDeGroupe, formation: Formation
) -> None:
    dans_un_sujet = {"message_thread_id": 12, "is_topic_message": True}
    await recevoir(app, bot, message=dans_le_groupe("/start CODE12", **dans_un_sujet))
    groupe = formation.recus[-1]["groupe_id"]
    assert bot.sujet == 12
    await agir(client, groupe, action="message", texte="Les staffs sont ouverts")
    assert bot.appels[-1][1]["message_thread_id"] == 12

    # Un code refusé ailleurs ne déplace pas le bot ; un nouveau code accepté, oui.
    formation.reponse = groupes.ReponseProduit(texte="Ce code ne marche plus")
    await recevoir(app, bot, message=dans_le_groupe("/start VIEUX"))
    await agir(client, groupe, action="message", texte="Encore")
    assert bot.appels[-1][1]["message_thread_id"] == 12
    formation.reponse = groupes.ReponseProduit(accepter=True, texte="C'est relié")
    # Une réponse à un message porte aussi un numéro de fil, sans être dans un sujet.
    await recevoir(app, bot, message=dans_le_groupe("/start CODE13", message_thread_id=40))
    await agir(client, groupe, action="message", texte="Encore")
    assert "message_thread_id" not in bot.appels[-1][1]


async def test_demande_d_entree(
    app: FastAPI, client: AsyncClient, bot: BotDeGroupe, formation: Formation
) -> None:
    demande = {
        "chat": {"id": GROUPE, "type": "supergroup"},
        "from": {"id": CHAT, "first_name": "Awa"},
        "user_chat_id": CHAT,
    }
    await recevoir(app, bot, chat_join_request=demande)
    assert bot.appels == []  # groupe inconnu : ses administrateurs décident

    await groupe_relie(app, bot, formation)
    formation.reponse = groupes.ReponseProduit(texte="Inscrivez-vous d'abord")
    await recevoir(app, bot, chat_join_request=demande)
    assert formation.recus[-1]["compte_id"] is None
    assert bot.methodes() == ["declineChatJoinRequest"]
    assert bot.messages[-1] == (CHAT, "Inscrivez-vous d'abord")

    await relier(app, client, bot, await inscrire(client))  # type: ignore[arg-type]
    formation.reponse = groupes.ReponseProduit(accepter=True, texte_groupe="Bienvenue Awa")
    await recevoir(app, bot, chat_join_request=demande)
    assert formation.recus[-1]["compte_id"]
    assert bot.appels[-1] == ("approveChatJoinRequest", {"chat_id": GROUPE, "user_id": CHAT})
    assert bot.messages[-1] == (GROUPE, "Bienvenue Awa")

    formation.en_panne = True
    await recevoir(app, bot, chat_join_request=demande)
    assert bot.methodes()[-1] == "declineChatJoinRequest" and bot.dernier() == groupes.PANNE


async def test_bouton_appuye(
    app: FastAPI, client: AsyncClient, bot: BotDeGroupe, formation: Formation
) -> None:
    appui = {"id": "9", "from": {"id": CHAT}, "data": "formation:p:abc"}
    await recevoir(app, bot, callback_query=appui)
    assert formation.recus == []  # sans compte relié, rien ne part
    assert bot.appels[-1][1] == {
        "callback_query_id": "9", "text": groupes.SANS_COMPTE, "show_alert": True,
    }  # fmt: skip
    assert len(groupes.SANS_COMPTE) <= 200

    await relier(app, client, bot, await inscrire(client))  # type: ignore[arg-type]
    await recevoir(app, bot, callback_query=appui)
    assert formation.recus[-1]["type"] == "bouton" and formation.recus[-1]["donnee"] == "p:abc"
    assert bot.appels[-1][1]["text"] == "Bien reçu"
    await recevoir(app, bot, callback_query={**appui, "data": "autre:x"})
    assert len(formation.recus) == 1 and bot.appels[-1][1]["text"] == ""


async def test_ecrire_et_tenir_la_parole(
    app: FastAPI, client: AsyncClient, bot: BotDeGroupe, formation: Formation
) -> None:
    groupe = await groupe_relie(app, bot, formation)
    rangee = [{"texte": "Je suis là", "donnee": "p:abc"}, {"texte": "Venir", "commencer": "staffs"}]
    bilan = await agir(
        client, groupe, action="message", texte="Staff ce soir", boutons=[rangee], epingler=True
    )
    assert bilan["message_id"] == 77
    assert bot.methodes()[-2:] == ["sendMessage", "pinChatMessage"]
    assert bot.appels[-2][1]["reply_markup"]["inline_keyboard"] == [
        [
            {"text": "Je suis là", "callback_data": "formation:p:abc"},
            {"text": "Venir", "url": "https://t.me/YasalEssaiBot?start=staffs"},
        ]
    ]
    # Sans droit d'épingler, le message est quand même parti : ce n'est pas un échec.
    bot.refus = {"pinChatMessage"}
    await agir(client, groupe, action="message", texte="Encore", epingler=True)
    bot.refus = set()

    await agir(client, groupe, action="ecriture", ouverte=True)  # jamais fermé : rien à rouvrir
    assert "setChatPermissions" not in bot.methodes()
    await agir(client, groupe, action="ecriture", ouverte=False)
    await agir(client, groupe, action="ecriture", ouverte=False)
    assert not any(bot.appels[-1][1]["permissions"].values())
    await agir(client, groupe, action="ecriture", ouverte=True)
    # Les réglages d'avant reviennent, même après deux fermetures.
    avant = {"can_send_messages": True, "can_send_polls": False}
    assert bot.appels[-1][1]["permissions"] == avant

    lien = await agir(client, groupe, action="lien")
    assert lien["lien"] == "https://t.me/+Essai123"
    etat = await client.get(f"/interne/v1/telegram/groupes/{groupe}?source=formation", headers=CLE)
    assert etat.json() == {
        "titre": "Staffs 1re année", "administrateur": True, "membres": 42,
        "manquants": ["épingler les messages", "ajouter des administrateurs"],
    }  # fmt: skip


async def test_parole_et_sortie(
    app: FastAPI, client: AsyncClient, bot: BotDeGroupe, formation: Formation
) -> None:
    groupe = await groupe_relie(app, bot, formation)
    refus = await agir(client, groupe, 409, action="parole", compte_id=str(uuid4()))
    assert "non relié" in refus["detail"]
    await relier(app, client, bot, await inscrire(client))  # type: ignore[arg-type]
    async with app.state.sessions() as session:
        compte = str(await session.scalar(select(LiaisonTelegram.utilisateur_id)))

    await agir(client, groupe, action="parole", compte_id=compte)
    promotion = {"chat_id": GROUPE, "user_id": CHAT, "can_manage_chat": True}
    assert bot.appels[-1] == ("promoteChatMember", promotion)
    bot.role = "creator"  # un vrai administrateur n'est jamais touché
    await agir(client, groupe, action="parole", compte_id=compte, ouverte=False)
    assert bot.methodes()[-1] == "getChatMember"
    bot.role = "left"
    await agir(client, groupe, 409, action="parole", compte_id=compte)

    await agir(client, groupe, action="exclure", compte_id=compte)
    assert bot.methodes()[-2:] == ["banChatMember", "unbanChatMember"]


async def test_routes_reservees_au_service(
    app: FastAPI, client: AsyncClient, bot: BotDeGroupe, formation: Formation
) -> None:
    groupe = await groupe_relie(app, bot, formation)
    adresse = f"/interne/v1/telegram/groupes/{groupe}/actions"
    corps = {"source": "formation", "action": "lien"}
    assert (await client.post(adresse, json=corps)).status_code == 403
    autre = await client.post(adresse, json={**corps, "source": "marche"}, headers=CLE)
    assert autre.status_code == 404  # le groupe d'un autre produit
    vu = await client.get("/interne/v1/telegram/bot", headers=CLE)
    assert vu.json() == {"nom": "YasalEssaiBot", "droits": groupes.DROITS}
    bot.refus = {"createChatInviteLink"}
    assert "not enough rights" in (await agir(client, groupe, 409, action="lien"))["detail"]
    assert JETON not in (await client.post(adresse, json=corps, headers=CLE)).text


async def test_bouton_dans_un_message_prive(
    app: FastAPI, client: AsyncClient, bot: BotDeGroupe
) -> None:
    await relier(app, client, bot, await inscrire(client))  # type: ignore[arg-type]
    async with app.state.sessions() as session:
        compte = str(await session.scalar(select(LiaisonTelegram.utilisateur_id)))
    message = {
        "compte_id": compte, "texte": "Demain, c'est votre exposé",
        "bouton": {"texte": "Je serai là", "donnee": "c:abc"},
    }  # fmt: skip
    envoi = {"source": "formation", "messages": [message]}
    assert (
        await client.post("/interne/v1/telegram/messages", json=envoi, headers=CLE)
    ).status_code == 200
    vus: list[Any] = []

    async def envoyer(chat_id: int, texte: str, bouton: Any = None) -> None:
        vus.append(bouton)

    bot.envoyer = envoyer  # type: ignore[method-assign]
    await telegram.distribuer_un_lot(app.state.sessions, bot)  # type: ignore[arg-type]
    assert vus == [{"text": "Je serai là", "callback_data": "formation:c:abc"}]


async def test_lien_des_staffs_en_prive(app: FastAPI, bot: BotDeGroupe) -> None:
    app.state.parametres.telegram_mini_app_formation = "https://formation.test/telegram"
    prive = {"chat": {"id": CHAT, "type": "private"}, "from": {"id": CHAT}, "text": "/start staffs"}
    await recevoir(app, bot, message=prive)
    assert bot.dernier() == telegram.STAFFS
