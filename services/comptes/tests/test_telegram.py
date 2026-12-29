import hashlib
import hmac
import json
import re
import time
from typing import Any
from urllib.parse import urlencode
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import select

from comptes import relais_sms, telegram
from comptes.models import JournalAudit, LiaisonTelegram, Utilisateur

from .conftest import MOT_DE_PASSE, entete, inscrire
from .test_mot_de_passe import FauxSms, demander_code, reinitialiser

JETON = "123456:jeton-secret-du-bot"
CHAT = 987654321


class FauxBot:
    """Remplace Telegram : garde les messages au lieu de les envoyer."""

    def __init__(self) -> None:
        self.messages: list[tuple[int, str]] = []
        self.boutons: list[dict[str, Any]] = []
        self.panne = False
        self.numeros_demandes = 0

    async def envoyer(
        self, chat_id: int, texte: str, *boutons: dict[str, Any] | None, sujet: int | None = None
    ) -> None:
        if self.panne:
            raise telegram.ErreurTelegram("sendMessage", "403 Forbidden", bloque=True)
        self.messages.append((chat_id, texte))
        self.boutons = [b for b in boutons if b is not None]

    async def demander_numero(self, chat_id: int, texte: str) -> None:
        self.messages.append((chat_id, texte))
        self.numeros_demandes += 1

    def dernier(self) -> str:
        return self.messages[-1][1]


@pytest.fixture
def bot(app: FastAPI) -> FauxBot:
    faux = FauxBot()
    app.state.telegram = faux
    app.state.parametres.telegram_jeton = SecretStr(JETON)
    app.state.parametres.telegram_bot = "YasalEssaiBot"
    return faux


@pytest.fixture
def sms(app: FastAPI) -> FauxSms:
    faux = FauxSms()
    app.state.expediteur_sms = faux
    return faux


def message(texte: str, chat_id: int = CHAT, type_: str = "private") -> dict[str, Any]:
    return {
        "update_id": 1,
        "message": {
            "chat": {"id": chat_id, "type": type_},
            "from": {"id": chat_id, "first_name": "Awa", "username": "awa_t"},
            "text": texte,
        },
    }


async def recu(app: FastAPI, bot: FauxBot, texte: str, chat_id: int = CHAT) -> str:
    await telegram.traiter(
        app.state.sessions,
        bot,
        app.state.parametres,
        message(texte, chat_id),  # type: ignore[arg-type]
    )
    return bot.dernier()


async def lien(client: AsyncClient, jetons: dict[str, Any]) -> str:
    reponse = await client.post("/api/v1/auth/telegram/liaison", headers=entete(jetons))
    assert reponse.status_code == 200, reponse.text
    adresse: str = reponse.json()["lien"]
    return adresse


async def relier(app: FastAPI, client: AsyncClient, bot: FauxBot, jetons: dict[str, Any]) -> str:
    adresse = await lien(client, jetons)
    charge = adresse.split("?start=", 1)[1]
    return await recu(app, bot, f"/start {charge}")


async def test_sans_bot_regle(client: AsyncClient) -> None:
    jetons = await inscrire(client)
    etat = await client.get("/api/v1/auth/telegram", headers=entete(jetons))
    assert etat.json() == {
        "disponible": False,
        "bot": None,
        "relie": False,
        "nom_telegram": None,
        "telephone": None,
        "relie_le": None,
        "sms": False,
    }
    refus = await client.post("/api/v1/auth/telegram/liaison", headers=entete(jetons))
    assert refus.status_code == 409
    assert (await client.get("/api/v1/auth/telegram")).status_code == 401


async def test_relier_mon_compte(app: FastAPI, client: AsyncClient, bot: FauxBot) -> None:
    jetons = await inscrire(client)
    adresse = await lien(client, jetons)
    assert re.fullmatch(r"https://t\.me/YasalEssaiBot\?start=[0-9a-f]{32}_\d{6}", adresse)
    assert len(adresse.split("=", 1)[1]) <= 64  # limite de Telegram

    reponse = await recu(app, bot, "/start " + adresse.split("=", 1)[1])
    assert "relié au compte de Awa Traoré" in reponse
    etat = (await client.get("/api/v1/auth/telegram", headers=entete(jetons))).json()
    assert etat["disponible"] and etat["relie"] and etat["bot"] == "YasalEssaiBot"
    assert etat["nom_telegram"] == "Awa (@awa_t)"

    # Le lien ne sert qu'une fois.
    autre = await recu(app, bot, "/start " + adresse.split("=", 1)[1], chat_id=111)
    assert autre == telegram.LIEN_INVALIDE
    async with app.state.sessions() as session:
        liaisons = list(await session.scalars(select(LiaisonTelegram)))
        actions = set(await session.scalars(select(JournalAudit.action)))
    assert [(lien_.chat_id) for lien_ in liaisons] == [CHAT]
    assert {"telegram.lien_demande", "telegram.relie"} <= actions


async def test_lien_faux_ou_illisible(app: FastAPI, client: AsyncClient, bot: FauxBot) -> None:
    jetons = await inscrire(client)
    adresse = await lien(client, jetons)
    compte, code = adresse.split("=", 1)[1].split("_")
    faux = f"{(int(code) + 1) % 10**6:06d}"
    for charge in (f"{compte}_{faux}", "nimportequoi", f"{compte}_12", f"{'0' * 32}_{code}"):
        assert await recu(app, bot, f"/start {charge}") == telegram.LIEN_INVALIDE
    async with app.state.sessions() as session:
        assert await session.scalar(select(LiaisonTelegram)) is None


async def test_accueil_aide_et_groupes(app: FastAPI, bot: FauxBot) -> None:
    assert await recu(app, bot, "/start") == telegram.ACCUEIL
    assert await recu(app, bot, "bonjour") == telegram.AIDE
    assert await recu(app, bot, "/delier") == telegram.PAS_RELIE
    await telegram.traiter(
        app.state.sessions,
        bot,  # type: ignore[arg-type]
        app.state.parametres,
        message("/start", chat_id=-100, type_="group"),
    )
    assert bot.dernier() == telegram.PAS_RELIE  # rien de plus : muet dans un groupe


async def test_code_oublie_par_telegram(
    app: FastAPI, client: AsyncClient, bot: FauxBot, sms: FauxSms
) -> None:
    jetons = await inscrire(client)
    await relier(app, client, bot, jetons)
    assert "Telegram" in (await demander_code(client))["message"]
    assert sms.messages == []
    chat_id, texte = bot.messages[-1]
    assert chat_id == CHAT and "votre code est" in texte
    code = re.search(r"\b(\d{6})\b", texte)
    assert code is not None
    assert (await reinitialiser(client, code.group(1))).status_code == 200


async def test_telegram_en_panne_le_code_part_par_sms(
    app: FastAPI, client: AsyncClient, bot: FauxBot, sms: FauxSms
) -> None:
    jetons = await inscrire(client)
    await relier(app, client, bot, jetons)
    bot.panne = True
    await demander_code(client)
    assert len(sms.messages) == 1
    assert (await reinitialiser(client, sms.dernier_code())).status_code == 200


async def test_sans_liaison_le_code_part_par_sms(
    client: AsyncClient, bot: FauxBot, sms: FauxSms
) -> None:
    await inscrire(client)
    await demander_code(client)
    assert len(sms.messages) == 1 and bot.messages == []


async def test_delier(app: FastAPI, client: AsyncClient, bot: FauxBot) -> None:
    jetons = await inscrire(client)
    await relier(app, client, bot, jetons)
    assert await recu(app, bot, "/delier") == telegram.DELIE_SANS_SMS
    assert not (await client.get("/api/v1/auth/telegram", headers=entete(jetons))).json()["relie"]

    await relier(app, client, bot, jetons)
    reponse = await client.delete("/api/v1/auth/telegram", headers=entete(jetons))
    assert reponse.status_code == 204
    assert not (await client.get("/api/v1/auth/telegram", headers=entete(jetons))).json()["relie"]


async def test_une_conversation_un_compte(app: FastAPI, client: AsyncClient, bot: FauxBot) -> None:
    awa = await inscrire(client)
    moussa = await inscrire(client, "76 00 00 02", "Moussa Keïta")
    await relier(app, client, bot, awa)
    assert "Moussa Keïta" in await relier(app, client, bot, moussa)  # même Telegram
    assert not (await client.get("/api/v1/auth/telegram", headers=entete(awa))).json()["relie"]
    assert (await client.get("/api/v1/auth/telegram", headers=entete(moussa))).json()["relie"]


async def test_mes_donnees_et_suppression(app: FastAPI, client: AsyncClient, bot: FauxBot) -> None:
    jetons = await inscrire(client)
    await relier(app, client, bot, jetons)
    donnees = (await client.get("/api/v1/auth/mes-donnees", headers=entete(jetons))).json()
    assert donnees["telegram"]["nom_telegram"] == "Awa (@awa_t)"
    assert str(CHAT) not in str(donnees)
    supprime = await client.post(
        "/api/v1/auth/suppression", json={"mot_de_passe": MOT_DE_PASSE}, headers=entete(jetons)
    )
    assert supprime.status_code == 204
    async with app.state.sessions() as session:
        assert await session.scalar(select(LiaisonTelegram)) is None


async def test_le_jeton_du_bot_ne_fuit_pas() -> None:
    """Une erreur de Telegram ne recopie jamais l'adresse d'appel, qui contient le jeton."""

    def repondre(requete: httpx.Request) -> httpx.Response:
        assert requete.url.path == f"/bot{JETON}/sendMessage"
        return httpx.Response(403, json={"ok": False, "description": "Forbidden: bot was blocked"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(repondre)) as client:
        client_bot = telegram.Telegram(JETON, client, "https://api.telegram.org")
        with pytest.raises(telegram.ErreurTelegram) as erreur:
            await client_bot.envoyer(CHAT, "bonjour")
    assert erreur.value.bloque
    assert JETON not in str(erreur.value) and "jeton-secret" not in repr(erreur.value)

    def couper(requete: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"impossible de joindre {requete.url}")

    async with httpx.AsyncClient(transport=httpx.MockTransport(couper)) as client:
        client_bot = telegram.Telegram(JETON, client, "https://api.telegram.org")
        with pytest.raises(telegram.ErreurTelegram) as erreur:
            await client_bot.envoyer(CHAT, "bonjour")
    assert "jeton-secret" not in str(erreur.value)
    assert erreur.value.__cause__ is None and erreur.value.__suppress_context__


async def test_le_bot_ecoute(app: FastAPI, client: AsyncClient) -> None:
    """La boucle du service comptes-telegram : commandes réglées, messages lus et répondus."""
    appels: list[tuple[str, dict[str, Any]]] = []
    lots = [[message("/start") | {"update_id": 41}, message("/aide") | {"update_id": 42}], []]

    def repondre(requete: httpx.Request) -> httpx.Response:
        methode = requete.url.path.rsplit("/", 1)[1]
        appels.append((methode, json.loads(requete.content or b"{}")))
        if methode == "getUpdates":
            return httpx.Response(200, json={"ok": True, "result": lots.pop(0)})
        return httpx.Response(200, json={"ok": True, "result": True})

    tours = iter([True, True, False])
    async with httpx.AsyncClient(transport=httpx.MockTransport(repondre)) as http:
        client_bot = telegram.Telegram(JETON, http, "https://api.telegram.org")
        await telegram.ecouter(
            app.state.parametres, app.state.sessions, client_bot, continuer=lambda: next(tours)
        )
    methodes = [m for m, _ in appels]
    assert methodes[:2] == ["deleteWebhook", "setMyCommands"]
    envois = [donnees["text"] for m, donnees in appels if m == "sendMessage"]
    assert envois == [telegram.ACCUEIL, telegram.AIDE]
    lectures = [donnees["offset"] for m, donnees in appels if m == "getUpdates"]
    assert lectures == [0, 43]  # chaque message n'est lu qu'une fois


CLE = "cle-partagee-entre-services"


@pytest.fixture
def services(app: FastAPI) -> str:
    app.state.parametres.cle_services = SecretStr(CLE)
    return CLE


async def ecrire(client: AsyncClient, messages: list[dict[str, Any]], cle: str = CLE) -> Any:
    return await client.post(
        "/interne/v1/telegram/messages",
        json={"source": "campagnes", "messages": messages},
        headers={"X-Cle-Service": cle},
    )


async def test_un_service_ecrit_aux_comptes_relies(
    app: FastAPI, client: AsyncClient, bot: FauxBot, services: str
) -> None:
    awa = await inscrire(client)
    moussa = await inscrire(client, "76 00 00 02", "Moussa Keïta")
    await relier(app, client, bot, awa)
    envoi = [
        {"compte_id": awa["utilisateur"]["id"], "texte": "Rappel : stand demain à 9 h"},
        {"compte_id": moussa["utilisateur"]["id"], "texte": "Rappel : stand demain à 9 h"},
    ]
    reponse = await ecrire(client, envoi)
    assert reponse.status_code == 200, reponse.text
    assert reponse.json() == {"relies": 1, "non_relies": 1, "par_sms": 0}

    assert await telegram.distribuer_un_lot(app.state.sessions, bot) == 1  # type: ignore[arg-type]
    assert bot.messages[-1] == (CHAT, "Rappel : stand demain à 9 h")
    assert await telegram.distribuer_un_lot(app.state.sessions, bot) == 0  # type: ignore[arg-type]
    donnees = (await client.get("/api/v1/auth/mes-donnees", headers=entete(awa))).json()
    assert donnees["messages_telegram"][0]["envoye"] is True


async def test_route_interne_fermee_sans_la_cle(
    app: FastAPI, client: AsyncClient, bot: FauxBot
) -> None:
    jetons = await inscrire(client)
    envoi = [{"compte_id": jetons["utilisateur"]["id"], "texte": "x"}]
    assert (await ecrire(client, envoi, cle="")).status_code == 403  # aucune clé réglée
    app.state.parametres.cle_services = SecretStr(CLE)
    assert (await ecrire(client, envoi, cle="mauvaise")).status_code == 403
    assert (await ecrire(client, envoi)).status_code == 200


async def test_bot_bloque_la_liaison_tombe(
    app: FastAPI, client: AsyncClient, bot: FauxBot, services: str
) -> None:
    jetons = await inscrire(client)
    await relier(app, client, bot, jetons)
    await ecrire(client, [{"compte_id": jetons["utilisateur"]["id"], "texte": "Annonce"}])
    bot.panne = True  # la personne a bloqué le bot
    await telegram.distribuer_un_lot(app.state.sessions, bot)  # type: ignore[arg-type]
    async with app.state.sessions() as session:
        assert await session.scalar(select(LiaisonTelegram)) is None
        message = await session.scalar(select(telegram.MessageTelegram))
    assert message is not None and message.abandonne_le is not None
    assert not (await client.get("/api/v1/auth/telegram", headers=entete(jetons))).json()["relie"]


async def test_sans_bot_rien_ne_part(client: AsyncClient, services: str) -> None:
    jetons = await inscrire(client)
    reponse = await ecrire(client, [{"compte_id": jetons["utilisateur"]["id"], "texte": "x"}])
    assert reponse.json() == {"relies": 0, "non_relies": 1, "par_sms": 0}


def init_data(utilisateur_id: int = CHAT, jeton: str = JETON, age: int = 0, **autres: str) -> str:
    """Ce que Telegram donne à la mini-app : des champs signés avec le jeton du bot."""
    champs = {
        "auth_date": str(int(time.time()) - age),
        "query_id": "AAH-essai",
        "user": json.dumps({"id": utilisateur_id, "first_name": "Awa", "username": "awa_t"}),
        "signature": "signature-ed25519-ignoree",
        **autres,
    }
    verification = "\n".join(f"{k}={v}" for k, v in sorted(champs.items()))
    cle = hmac.new(b"WebAppData", jeton.encode(), hashlib.sha256).digest()
    champs["hash"] = hmac.new(cle, verification.encode(), hashlib.sha256).hexdigest()
    return urlencode(champs)


async def mini_app(client: AsyncClient, donnees: str, jetons: dict[str, Any] | None = None) -> Any:
    chemin = "/api/v1/auth/telegram/mini-app" + ("/liaison" if jetons else "")
    return await client.post(
        chemin, json={"init_data": donnees}, headers=entete(jetons) if jetons else {}
    )


def test_signature_de_telegram() -> None:
    bon = init_data()
    assert telegram.verifier_init_data(JETON, bon, 3600) == {
        "id": CHAT,
        "first_name": "Awa",
        "username": "awa_t",
    }
    assert telegram.verifier_init_data("999:autre-jeton", bon, 3600) is None
    assert telegram.verifier_init_data(JETON, bon.replace("Awa", "Moussa"), 3600) is None
    assert telegram.verifier_init_data(JETON, init_data(age=7200), 3600) is None
    assert telegram.verifier_init_data(JETON, bon + "&hash=00", 3600) is None
    assert telegram.verifier_init_data(JETON, "n'importe quoi", 3600) is None
    assert telegram.verifier_init_data("", bon, 3600) is None


async def test_la_mini_app_ouvre_la_session_d_un_compte_relie(
    app: FastAPI, client: AsyncClient, bot: FauxBot
) -> None:
    assert (await mini_app(client, init_data())).json()["detail"]["code"] == "non_relie"
    jetons = await inscrire(client)
    await relier(app, client, bot, jetons)
    reponse = await mini_app(client, init_data())
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["utilisateur"]["nom"] == "Awa Traoré"
    assert (await mini_app(client, init_data(jeton="999:faux"))).status_code == 401
    async with app.state.sessions() as session:
        assert "connexion.telegram" in set(await session.scalars(select(JournalAudit.action)))


async def test_pas_de_mini_app_pour_l_equipe(
    app: FastAPI, client: AsyncClient, bot: FauxBot
) -> None:
    jetons = await inscrire(client)
    await relier(app, client, bot, jetons)
    async with app.state.sessions() as session:
        utilisateur = await session.get(Utilisateur, jetons["utilisateur"]["id"])
        assert utilisateur is not None
        utilisateur.roles = ["boutique:admin"]
        await session.commit()
    reponse = await mini_app(client, init_data())
    assert reponse.status_code == 401
    assert reponse.json()["detail"]["code"] == "connexion_requise"


async def test_relier_depuis_la_mini_app(app: FastAPI, client: AsyncClient, bot: FauxBot) -> None:
    jetons = await inscrire(client)
    assert (await mini_app(client, init_data(jeton="999:faux"), jetons)).status_code == 401
    reponse = await mini_app(client, init_data(), jetons)
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["relie"] and reponse.json()["nom_telegram"] == "Awa (@awa_t)"
    assert (await mini_app(client, init_data())).status_code == 200  # la session s'ouvre


async def test_commande_boutique(app: FastAPI, bot: FauxBot) -> None:
    assert await recu(app, bot, "/boutique") == telegram.BOUTIQUE_ABSENTE
    app.state.parametres.telegram_mini_app = "https://boutique.exemple.ml/telegram"
    assert await recu(app, bot, "/boutique") == telegram.BOUTIQUE


class FauxExpediteur:
    def __init__(self, en_panne: bool = False) -> None:
        self.envoyes: list[tuple[str, str]] = []
        self.en_panne = en_panne

    async def envoyer(self, destinataire: str, message: str) -> str | None:
        if self.en_panne:
            raise RuntimeError("fournisseur indisponible")
        self.envoyes.append((destinataire, message))
        return None


async def test_relais_sms_pour_les_comptes_sans_telegram(
    app: FastAPI, client: AsyncClient, bot: FauxBot, services: str
) -> None:
    awa = await inscrire(client)
    moussa = await inscrire(client, "76 00 00 02", "Moussa Keïta")
    await relier(app, client, bot, awa)
    envoi = [
        {"compte_id": awa["utilisateur"]["id"], "texte": "Les publications du jour sont prêtes"},
        {"compte_id": moussa["utilisateur"]["id"], "texte": "Les publications du jour sont prêtes"},
    ]
    corps = {"source": "campagnes", "messages": envoi, "texte_sms": "Votre publication du jour"
             " est prête : https://campagnes.exemple.ml/benevole/aujourdhui"}  # fmt: skip
    entetes = {"X-Cle-Service": CLE}

    # Relais éteint (par défaut) : rien par SMS.
    reponse = await client.post("/interne/v1/telegram/messages", json=corps, headers=entetes)
    assert reponse.json() == {"relies": 1, "non_relies": 1, "par_sms": 0}

    # Allumé : seul le compte sans Telegram reçoit le SMS, au plus deux par jour.
    app.state.parametres.sms_relais_actif = True
    for attendu in (1, 1, 0):
        reponse = await client.post("/interne/v1/telegram/messages", json=corps, headers=entetes)
        assert reponse.json()["par_sms"] == attendu

    expediteur = FauxExpediteur()
    assert await relais_sms.distribuer_un_lot(app.state.sessions, expediteur) == 2
    assert [d for d, _ in expediteur.envoyes] == ["+22376000002", "+22376000002"]
    assert "publication du jour est prete" in expediteur.envoyes[0][1]  # alphabet GSM
    assert await relais_sms.distribuer_un_lot(app.state.sessions, expediteur) == 0

    # Les rappels reçus par SMS sont dans « mes données ».
    donnees = (await client.get("/api/v1/auth/mes-donnees", headers=entete(moussa))).json()
    assert len(donnees["rappels_sms"]) == 2 and donnees["rappels_sms"][0]["envoye"] is True


async def test_relais_sms_reessaie_puis_abandonne(
    app: FastAPI, client: AsyncClient, services: str
) -> None:
    moussa = await inscrire(client, "76 00 00 02", "Moussa Keïta")
    app.state.parametres.sms_relais_actif = True
    corps = {
        "source": "campagnes",
        "messages": [{"compte_id": moussa["utilisateur"]["id"], "texte": "Rappel"}],
        "texte_sms": "Rappel : vos missions de demain",
    }
    reponse = await client.post(
        "/interne/v1/telegram/messages", json=corps, headers={"X-Cle-Service": CLE}
    )
    assert reponse.json() == {"relies": 0, "non_relies": 1, "par_sms": 1}
    en_panne = FauxExpediteur(en_panne=True)
    for _ in range(relais_sms.ESSAIS_MAX):
        assert await relais_sms.distribuer_un_lot(app.state.sessions, en_panne) == 1
    # Abandonné : il ne repart plus.
    assert await relais_sms.distribuer_un_lot(app.state.sessions, FauxExpediteur()) == 0


async def test_espace_etudiants_dans_le_bot(app: FastAPI, bot: FauxBot) -> None:
    parametres = app.state.parametres
    # Pas réglé : le bot n'en parle nulle part.
    assert "etudiants" not in str(telegram.commandes(parametres))
    assert await recu(app, bot, "/etudiants") == telegram.AIDE
    await recu(app, bot, "/start")
    assert bot.dernier() == telegram.ACCUEIL

    parametres.telegram_mini_app_formation = "https://formation.exemple.ml/telegram"
    assert telegram.commandes(parametres)[1]["command"] == "etudiants"
    assert await recu(app, bot, "/etudiants") == telegram.ETUDIANTS
    assert await recu(app, bot, "/start") == telegram.ACCUEIL
    assert bot.boutons == telegram.boutons_menu(parametres)
    assert telegram.bouton_etudiants(parametres)["web_app"]["url"].endswith("/telegram")


async def test_inscription_et_connexion_par_statut(
    app: FastAPI, client: AsyncClient, bot: FauxBot
) -> None:
    parametres = app.state.parametres
    # Aucun espace réglé : ni commande au menu, ni bouton vide.
    assert "inscription" not in str(telegram.commandes(parametres))
    assert await recu(app, bot, "/inscription") == telegram.AIDE

    parametres.telegram_mini_app_formation = "https://formation.exemple.ml/telegram"
    parametres.telegram_site_professionnels = "https://professionnels.exemple.ml"
    noms = [c["command"] for c in telegram.commandes(parametres)]
    assert noms.index("inscription") < noms.index("connexion") < noms.index("aide")

    assert await recu(app, bot, "/inscription") == telegram.INSCRIPTION
    assert [b.get("url") or b["web_app"]["url"] for b in bot.boutons] == [
        "https://formation.exemple.ml/telegram",
        "https://formation.exemple.ml/telegram?vers=staffs",
        "https://professionnels.exemple.ml/inscription",
    ]
    assert await recu(app, bot, "/connexion") == telegram.CONNEXION
    assert bot.boutons[-1]["url"] == "https://professionnels.exemple.ml/connexion"

    # Un Telegram déjà relié n'a pas de second compte à créer.
    awa = await inscrire(client)
    await relier(app, client, bot, awa)
    for commande in ("/inscription", "/connexion"):
        reponse = await recu(app, bot, commande)
        assert reponse == telegram.DEJA_RELIE.format(awa["utilisateur"]["nom"])
        assert bot.boutons[-1]["url"] == "https://professionnels.exemple.ml/connexion"


async def test_boutique_de_la_communaute_dans_le_bot(app: FastAPI, bot: FauxBot) -> None:
    parametres = app.state.parametres
    # Pas réglée : le bot n'en parle nulle part.
    assert "marche" not in str(telegram.commandes(parametres))
    assert await recu(app, bot, "/marche") == telegram.AIDE

    parametres.telegram_mini_app_marche = "https://marche.exemple.ml/telegram"
    assert telegram.commandes(parametres)[1]["command"] == "marche"
    assert await recu(app, bot, "/marche") == telegram.MARCHE
    assert await recu(app, bot, "/start") == telegram.ACCUEIL
    assert bot.boutons == telegram.boutons_menu(parametres)
    assert telegram.bouton_marche(parametres)["web_app"]["url"].endswith("/telegram")


async def test_menu_un_bouton_par_outil(app: FastAPI, bot: FauxBot) -> None:
    parametres = app.state.parametres
    # Rien de réglé : le message part sans bouton.
    assert await recu(app, bot, "/menu") == telegram.MENU
    assert bot.boutons == []

    parametres.telegram_mini_app = "https://boutique.exemple.ml/telegram"
    parametres.telegram_mini_app_marche = "https://marche.exemple.ml/telegram"
    parametres.telegram_mini_app_formation = "https://formation.exemple.ml/telegram"
    parametres.telegram_site_campagnes = "https://campagnes.exemple.ml"
    parametres.telegram_site_professionnels = "https://professionnels.exemple.ml"
    parametres.telegram_site_prestations = "https://prestations.exemple.ml"
    assert await recu(app, bot, "/start") == telegram.ACCUEIL
    assert [b["web_app"]["url"] for b in bot.boutons[:3]] == [
        "https://boutique.exemple.ml/telegram",
        "https://marche.exemple.ml/telegram",
        "https://formation.exemple.ml/telegram",
    ]
    assert [b["url"] for b in bot.boutons[3:]] == [
        "https://campagnes.exemple.ml",
        "https://professionnels.exemple.ml",
        "https://prestations.exemple.ml",
    ]


async def test_un_bouton_par_ligne() -> None:
    recus: list[dict[str, Any]] = []

    def repondre(requete: httpx.Request) -> httpx.Response:
        recus.append(json.loads(requete.content))
        return httpx.Response(200, json={"ok": True, "result": {}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(repondre)) as http:
        client_bot = telegram.Telegram(JETON, http, "https://api.telegram.org")
        await client_bot.envoyer(CHAT, "sans bouton")
        await client_bot.envoyer(CHAT, "deux", {"text": "a"}, {"text": "b"})
        await client_bot.envoyer(CHAT, "en file, sans bouton", None, sujet=4)
    assert "reply_markup" not in recus[0]
    assert recus[1]["reply_markup"] == {"inline_keyboard": [[{"text": "a"}], [{"text": "b"}]]}
    assert "reply_markup" not in recus[2]
    assert recus[2]["message_thread_id"] == 4


async def test_un_service_ecrit_a_son_equipe(
    app: FastAPI, client: AsyncClient, bot: FauxBot, services: str
) -> None:
    awa = await inscrire(client)
    moussa = await inscrire(client, "76 00 00 02", "Moussa Keïta")
    await relier(app, client, bot, awa)

    async def donner(jetons: dict[str, Any], *roles: str) -> None:
        async with app.state.sessions() as session:
            compte = await session.get(Utilisateur, UUID(jetons["utilisateur"]["id"]))
            assert compte is not None
            compte.roles = list(roles)
            await session.commit()

    async def envoyer(role: str = "marche:admin", cle: str = CLE) -> Any:
        return await client.post(
            "/interne/v1/telegram/equipe",
            json={"source": "marche", "role": role, "texte": "Nouvelle boutique à vérifier"},
            headers={"X-Cle-Service": cle},
        )

    assert (await envoyer(cle="mauvaise")).status_code == 403
    assert (await envoyer(role="formation:admin")).status_code == 403
    assert (await envoyer(role="admin")).status_code == 403
    assert (await envoyer()).json() == {"relies": 0, "non_relies": 0, "par_sms": 0}
    await donner(awa, "admin")  # personne n'a le rôle : l'administrateur est prévenu
    assert (await envoyer()).json()["relies"] == 1
    await donner(moussa, "marche:admin")  # l'équipe existe : elle seule, même non reliée
    assert (await envoyer()).json() == {"relies": 0, "non_relies": 1, "par_sms": 0}
