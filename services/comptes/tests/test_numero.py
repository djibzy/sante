"""Confirmer son numéro, en changer, corriger son nom ; les appareils ; l'annuaire prévenu."""

# ruff: noqa: F811 - les paramètres « bot » et « sms » sont des fixtures importées

import re
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from pydantic import SecretStr
from sqlalchemy import any_, literal, select

from comptes import annuaire, telegram
from comptes.models import JournalAudit, LiaisonTelegram, MessageTelegram, Utilisateur

from .conftest import MOT_DE_PASSE, RACINE, entete, inscrire
from .test_mot_de_passe import FauxSms
from .test_telegram import CHAT, FauxBot, bot, relier, sms  # noqa: F401

NOUVEAU = "+22370000009"
CLE = "cle-partagee-entre-services"


async def demander(
    client: AsyncClient, jetons: dict[str, Any], numero: str, **autres: Any
) -> Response:
    corps = {"telephone": numero, **autres}
    return await client.post("/api/v1/auth/numero", json=corps, headers=entete(jetons))


async def confirmer(client: AsyncClient, jetons: dict[str, Any], code: str) -> Response:
    return await client.post(
        "/api/v1/auth/numero/confirmation", json={"code": code}, headers=entete(jetons)
    )


def code_de(message: str) -> str:
    trouve = re.search(r"\b\d{6}\b", message)
    assert trouve
    return trouve[0]


async def test_confirmer_par_sms(client: AsyncClient, sms: FauxSms) -> None:
    jetons = await inscrire(client)
    assert jetons["utilisateur"]["telephone_verifie"] is False
    envoi = await demander(client, jetons, "76 12 34 56")  # son propre numéro : sans mot de passe
    assert envoi.status_code == 200, envoi.text
    assert envoi.json()["par_sms"] is True
    destinataire, texte = sms.messages[-1]
    assert destinataire == "+22376123456"
    assert (await confirmer(client, jetons, "000000")).status_code == 400
    fait = await confirmer(client, jetons, code_de(texte))
    assert fait.json()["utilisateur"]["telephone_verifie"] is True
    assert (await confirmer(client, jetons, code_de(texte))).status_code == 400  # une seule fois


async def test_changer_de_numero(app: FastAPI, client: AsyncClient, sms: FauxSms) -> None:
    jetons = await inscrire(client)
    await inscrire(client, "76 00 00 01", "Autre")
    assert (await demander(client, jetons, NOUVEAU)).status_code == 400
    assert (await demander(client, jetons, NOUVEAU, mot_de_passe="faux")).status_code == 400
    pris = await demander(client, jetons, "76 00 00 01", mot_de_passe=MOT_DE_PASSE)
    assert pris.status_code == 409
    assert not sms.messages

    assert (await demander(client, jetons, NOUVEAU, mot_de_passe=MOT_DE_PASSE)).status_code == 200
    assert sms.messages[-1][0] == NOUVEAU
    fait = await confirmer(client, jetons, code_de(sms.messages[-1][1]))
    assert fait.json()["utilisateur"]["telephone"] == NOUVEAU
    assert sms.messages[-1][0] == "+22376123456"  # l'ancien numéro est prévenu
    for numero, attendu in (("76 12 34 56", 401), (NOUVEAU, 200)):
        connexion = await client.post(
            "/api/v1/auth/connexion", json={"telephone": numero, "mot_de_passe": MOT_DE_PASSE}
        )
        assert connexion.status_code == attendu


async def test_le_numero_pris_entre_temps(client: AsyncClient, sms: FauxSms) -> None:
    jetons = await inscrire(client)
    await demander(client, jetons, NOUVEAU, mot_de_passe=MOT_DE_PASSE)
    code = code_de(sms.messages[-1][1])
    await inscrire(client, NOUVEAU, "Plus rapide")
    assert (await confirmer(client, jetons, code)).status_code == 409
    moi = await client.get("/api/v1/auth/moi", headers=entete(jetons))
    assert moi.json()["telephone"] == "+22376123456"


async def test_aucun_moyen(client: AsyncClient) -> None:
    jetons = await inscrire(client)
    refus = await demander(client, jetons, "76 12 34 56")
    assert refus.status_code == 409
    assert "écrivez à l'équipe" in refus.json()["detail"]


async def partager(app: FastAPI, faux: FauxBot, numero: str, *, de: int = CHAT) -> str:
    message = {
        "message": {
            "chat": {"id": CHAT, "type": "private"},
            "from": {"id": CHAT},
            "contact": {"user_id": de, "phone_number": numero},
        }
    }
    await telegram.traiter(app.state.sessions, faux, app.state.parametres, message)  # type: ignore[arg-type]
    return faux.dernier()


async def test_confirmer_par_telegram(app: FastAPI, client: AsyncClient, bot: FauxBot) -> None:
    jetons = await inscrire(client)
    assert await partager(app, bot, "22376123456") == telegram.PAS_RELIE
    # Pas encore relié : le même lien relie, puis le bot demande le numéro.
    envoi = (await demander(client, jetons, "76 12 34 56")).json()
    assert envoi["par_sms"] is False
    charge = envoi["lien_telegram"].split("start=")[1]
    await telegram.traiter(
        app.state.sessions, bot, app.state.parametres,
        {"message": {"chat": {"id": CHAT, "type": "private"}, "from": {"id": CHAT},
                     "text": f"/start {charge}"}},
    )  # type: ignore[arg-type]  # fmt: skip
    assert bot.numeros_demandes == 1
    # La fiche d'une autre personne ne prouve rien ; un autre numéro non plus.
    assert await partager(app, bot, "22376123456", de=1) == telegram.NUMERO_PAS_LE_VOTRE
    assert "+223 70 00 00 09" in await partager(app, bot, NOUVEAU)
    assert await partager(app, bot, "22376123456") == telegram.NUMERO_CONFIRME
    etat = await client.get("/api/v1/auth/numero", headers=entete(jetons))
    assert etat.json()["confirme"] is True

    # Déjà relié : un lien direct, et le numéro change sans SMS.
    envoi = (await demander(client, jetons, NOUVEAU, mot_de_passe=MOT_DE_PASSE)).json()
    assert envoi["lien_telegram"].endswith("?start=numero")
    assert "+223 70 00 00 09" in await partager(app, bot, NOUVEAU)
    async with app.state.sessions() as session:
        compte = await session.scalar(select(Utilisateur))
        assert compte.telephone == NOUVEAU
        assert await session.scalar(select(MessageTelegram)) is not None  # prévenue


async def test_corriger_mon_nom(client: AsyncClient) -> None:
    jetons = await inscrire(client)
    for nom, attendu in (("  Awa   Koné ", 200), ("  ", 422)):
        reponse = await client.put("/api/v1/auth/nom", json={"nom": nom}, headers=entete(jetons))
        assert reponse.status_code == attendu
    moi = await client.get("/api/v1/auth/moi", headers=entete(jetons))
    assert moi.json()["nom"] == "Awa Koné"


async def test_mes_appareils(client: AsyncClient) -> None:
    jetons = await inscrire(client)
    corps = {"telephone": "76 12 34 56", "mot_de_passe": MOT_DE_PASSE, "appareil": "navigateur"}
    agent = "Mozilla/5.0 (Linux; Android 14) Chrome/120.0 Mobile Safari/537.36"
    ancien = client.cookies.get("sante_rafraichissement")
    autre = (
        await client.post("/api/v1/auth/connexion", json=corps, headers={"User-Agent": agent})
    ).json()
    liste = (await client.get("/api/v1/auth/appareils", headers=entete(jetons))).json()
    assert [(a["nom"], a["actuel"]) for a in liste][0] == ("Chrome sur Android", True)
    assert len(liste) == 2

    # Le premier appareil renouvelle son jeton ; le couper par son ancien identifiant marche.
    client.cookies.clear()
    renouvele = await client.post(
        "/api/v1/auth/rafraichir", json={"jeton_rafraichissement": ancien}
    )
    assert renouvele.status_code == 200
    adresse = f"/api/v1/auth/appareils/{liste[1]['id']}"
    etranger = await inscrire(client, "76 00 00 01", "Autre")
    assert (await client.delete(adresse, headers=entete(etranger))).status_code == 404
    assert (await client.delete(adresse, headers=entete(autre))).status_code == 204
    nouveau = renouvele.json()["jeton_rafraichissement"]
    client.cookies.clear()
    refus = await client.post("/api/v1/auth/rafraichir", json={"jeton_rafraichissement": nouveau})
    assert refus.status_code == 401


async def test_deconnecter_les_autres_et_savoir_si_connecte(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/auth/session")).json() == {"connecte": False}
    premier = await inscrire(client)
    corps = {"telephone": "76 12 34 56", "mot_de_passe": MOT_DE_PASSE}
    ici = (await client.post("/api/v1/auth/connexion", json=corps)).json()
    cookie = client.cookies.get("sante_rafraichissement")
    assert (await client.get("/api/v1/auth/session")).json() == {"connecte": True}
    assert client.cookies.get("sante_rafraichissement") == cookie  # rien n'est renouvelé
    assert (await client.delete("/api/v1/auth/appareils", headers=entete(ici))).status_code == 204
    liste = (await client.get("/api/v1/auth/appareils", headers=entete(ici))).json()
    assert [a["actuel"] for a in liste] == [True]
    client.cookies.clear()
    brut = {"jeton_rafraichissement": premier["jeton_rafraichissement"]}
    assert (await client.post("/api/v1/auth/rafraichir", json=brut)).status_code == 401


class FauxAnnuaire:
    def __init__(self) -> None:
        self.appels: list[tuple[str, str, Any]] = []
        self.en_panne = False
        self.ouvert = True
        self.centres: list[dict[str, Any]] = []
        self.sante = True

    def repondre(self, requete: httpx.Request) -> httpx.Response:
        self.appels.append((requete.method, requete.url.path, requete.content))
        if self.en_panne:
            return httpx.Response(503)
        if requete.url.path.startswith("/interne"):
            assert requete.headers["X-Cle-Service"] == CLE
            return httpx.Response(204)
        if requete.url.path.endswith("/referentiel"):
            return httpx.Response(200, json={"ouvert": self.ouvert})
        page = {
            "compris": True,
            "besoins": ["maternite"] if self.sante else [],
            "commune": None,
            "nuit": False,
            "total": len(self.centres),
            "elements": self.centres[:3],
        }
        return httpx.Response(200, json=page)


@pytest.fixture
def faux_annuaire(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> Iterator[FauxAnnuaire]:
    faux = FauxAnnuaire()
    app.state.parametres.url_annuaire = "http://annuaire"
    app.state.parametres.telegram_site_annuaire = "https://annuaire.exemple.ml"
    app.state.parametres.cle_services = SecretStr(CLE)
    vrai = httpx.AsyncClient

    class Client(vrai):  # type: ignore[misc,valid-type]
        def __init__(self, **options: Any) -> None:
            options.setdefault("transport", httpx.MockTransport(faux.repondre))
            super().__init__(**options)

    monkeypatch.setattr(httpx, "AsyncClient", Client)
    annuaire._ouvert.clear()
    yield faux
    annuaire._ouvert.clear()


async def donner_role(app: FastAPI, role: str) -> None:
    async with app.state.sessions() as session:
        compte = await session.scalar(select(Utilisateur))
        compte.roles = [role]
        await session.commit()


async def supprimer(client: AsyncClient, jetons: dict[str, Any]) -> int:
    corps = {"mot_de_passe": MOT_DE_PASSE}
    reponse = await client.post("/api/v1/auth/suppression", json=corps, headers=entete(jetons))
    return reponse.status_code


async def test_l_annuaire_apprend_nom_numero_et_suppression(
    app: FastAPI,
    client: AsyncClient,
    sms: FauxSms,
    faux_annuaire: FauxAnnuaire,
) -> None:
    jetons = await inscrire(client)
    await donner_role(app, "annuaire:verificateur")
    await client.put("/api/v1/auth/nom", json={"nom": "Awa Koné"}, headers=entete(jetons))
    await demander(client, jetons, NOUVEAU, mot_de_passe=MOT_DE_PASSE)
    await confirmer(client, jetons, code_de(sms.messages[-1][1]))
    assert [a[0] for a in faux_annuaire.appels] == ["PUT", "PUT"]
    assert NOUVEAU.encode() in faux_annuaire.appels[-1][2]

    # Un rôle se retire encore par l'ancien numéro, que l'annuaire a pu garder.
    corps = {"source": "annuaire", "telephone": "76 12 34 56", "role": "annuaire:verificateur",
             "retirer": True, "demande_par": jetons["utilisateur"]["id"]}  # fmt: skip
    retire = await client.post("/interne/v1/roles", json=corps, headers={"X-Cle-Service": CLE})
    assert retire.status_code == 200, retire.text
    assert (retire.json()["roles"], retire.json()["telephone"]) == ([], NOUVEAU)

    await donner_role(app, "annuaire:verificateur")
    faux_annuaire.en_panne = True
    assert await supprimer(client, jetons) == 503  # rien n'est perdu, la personne recommence
    faux_annuaire.en_panne = False
    assert await supprimer(client, jetons) == 204
    assert faux_annuaire.appels[-1][0] == "DELETE"
    async with app.state.sessions() as session:
        traces = list(await session.scalars(select(JournalAudit)))
    assert not any("22376123456" in str(t.details) for t in traces)


async def test_un_compte_sans_lien_avec_l_annuaire_ne_l_appelle_pas(
    client: AsyncClient, faux_annuaire: FauxAnnuaire
) -> None:
    faux_annuaire.en_panne = True
    assert await supprimer(client, await inscrire(client)) == 204
    assert faux_annuaire.appels == []


async def test_numero_exige_pour_un_role(app: FastAPI, client: AsyncClient) -> None:
    app.state.parametres.cle_services = SecretStr(CLE)
    app.state.parametres.numero_exige = True
    jetons = await inscrire(client)
    corps = {"source": "annuaire", "telephone": "76 12 34 56", "role": "annuaire:admin",
             "demande_par": jetons["utilisateur"]["id"]}  # fmt: skip
    refus = await client.post("/interne/v1/roles", json=corps, headers={"X-Cle-Service": CLE})
    assert refus.status_code == 409
    assert "confirmé son numéro" in refus.json()["detail"]


def centre(nom: str) -> dict[str, Any]:
    return {
        "nom": nom,
        "quartier": "Lafiabougou",
        "commune": "commune-4",
        "telephone": "+22320220001",
        "telephone_2": None,
        "ouvert_maintenant": True,
    }


async def ecrire(app: FastAPI, faux: FauxBot, texte: str) -> str:
    message = {"message": {"chat": {"id": CHAT, "type": "private"}, "text": texte}}
    await telegram.traiter(app.state.sessions, faux, app.state.parametres, message)  # type: ignore[arg-type]
    return faux.dernier()


async def test_le_bot_cherche_un_centre(
    app: FastAPI,
    bot: FauxBot,
    faux_annuaire: FauxAnnuaire,
) -> None:
    app.state.parametres.whatsapp = "+223 70 00 00 00"
    faux_annuaire.centres = [centre(f"Centre {n}") for n in range(5)]
    reponse = await ecrire(app, bot, "maternité commune 4")
    assert reponse.startswith(
        "Centre 0\nLafiabougou, commune 4. Ouvert maintenant\n+223 20 22 00 01"
    )
    assert "Centre 3" not in reponse and "Et 2 autres" in reponse
    assert reponse.endswith(telegram.AVANT_DE_PARTIR)
    assert bot.boutons == [{"text": "Ouvrir l'annuaire", "url": "https://annuaire.exemple.ml"}]

    faux_annuaire.centres = []
    assert await ecrire(app, bot, "scanner") == telegram.RIEN_TROUVE
    assert bot.boutons[0]["url"] == "https://wa.me/22370000000"
    faux_annuaire.sante = False
    assert (await ecrire(app, bot, "bonjour")).startswith(telegram.AIDE)
    faux_annuaire.en_panne = True
    assert (await ecrire(app, bot, "maternité")).startswith(telegram.AIDE)


async def test_l_annuaire_au_menu_quand_il_est_pret(
    app: FastAPI,
    bot: FauxBot,
    faux_annuaire: FauxAnnuaire,
) -> None:
    faux_annuaire.ouvert = False
    assert await ecrire(app, bot, "/menu") == telegram.MENU
    assert not any("soin" in b["text"] for b in bot.boutons)
    annuaire._ouvert.clear()
    faux_annuaire.ouvert = True
    assert telegram.CHERCHER in await ecrire(app, bot, "/start")
    assert any(b["text"] == "🔎 Trouver un soin" for b in bot.boutons)
    appels = len(faux_annuaire.appels)
    await ecrire(app, bot, "/menu")
    assert len(faux_annuaire.appels) == appels  # la réponse est gardée dix minutes


async def test_ecrire_a_l_equipe_et_nommer(
    app: FastAPI,
    client: AsyncClient,
    bot: FauxBot,
) -> None:
    app.state.parametres.cle_services = SecretStr(CLE)
    jetons = await inscrire(client)
    await relier(app, client, bot, jetons)
    await inscrire(client, "76 00 00 01", "Autre")
    await donner_role(app, "annuaire:verificateur")
    entetes = {"X-Cle-Service": CLE}
    corps: dict[str, Any] = {
        "source": "annuaire",
        "roles": ["annuaire:admin", "annuaire:verificateur"],
        "texte": "Une erreur est signalée.",
        "bouton": {"texte": "Ouvrir la fiche", "url": "https://annuaire.exemple.ml/equipe"},
    }
    chemin = "/interne/v1/equipe/messages"
    assert (await client.post(chemin, json=corps)).status_code == 403
    hors = {**corps, "roles": ["boutique:admin"]}
    assert (await client.post(chemin, json=hors, headers=entetes)).status_code == 403
    envoye = await client.post(chemin, json=corps, headers=entetes)
    async with app.state.sessions() as session:
        porteur = await session.scalar(
            select(Utilisateur).where(literal("annuaire:verificateur") == any_(Utilisateur.roles))
        )
        relie = await session.scalar(select(LiaisonTelegram.utilisateur_id))
    assert envoye.json() == {"envoyes": int(porteur.id == relie)}
    demande = {"comptes": [str(porteur.id)]}
    noms = await client.post("/interne/v1/comptes/noms", json=demande, headers=entetes)
    assert noms.json() == {str(porteur.id): porteur.nom}


def test_l_accueil_montre_les_vrais_boutons_du_bot(app: FastAPI) -> None:
    """La bulle de la page d'accueil recopie le menu du bot : elle ne doit pas s'en écarter."""
    p = app.state.parametres.model_copy(
        update={
            "telegram_mini_app": "https://x",
            "telegram_mini_app_marche": "https://x",
            "telegram_mini_app_formation": "https://x",
            "telegram_site_campagnes": "https://x",
            "telegram_site_professionnels": "https://x",
            "telegram_site_prestations": "https://x",
            "telegram_site_annuaire": "https://x",
            "whatsapp": "22370000000",
        }
    )
    page = RACINE.parents[1] / "web/accueil/app/components/UnSeulCompte.vue"
    liste = re.search(r"const MENU = \[(.*?)\n\]", page.read_text(), re.S)
    assert liste
    montres = [
        m.replace("\\'", "'") for m in re.findall(r"'((?:[^'\\]|\\.)*)',\n", liste[1] + "\n")
    ]
    assert montres == [b["text"] for b in telegram.boutons_menu(p, annuaire_ouvert=True)]
