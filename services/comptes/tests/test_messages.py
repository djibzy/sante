"""« Écrire à l'équipe » : avec ou sans compte, chacun ne lit que sa conversation."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import FastAPI
from httpx import AsyncClient, Response
from pydantic import SecretStr
from sqlalchemy import select, text

from comptes.entretien import CONVERSATION_JOURS, entretenir
from comptes.models import JournalAudit, LiaisonTelegram, MessageTelegram

from .conftest import MOT_DE_PASSE, entete, inscrire
from .test_aide import equipe

SAISIE = {"nom": "Oumar", "sujet": "question", "texte": "Livrez-vous à Kati ?"}


async def ecrire(
    client: AsyncClient, chemin: str = "", entetes: dict[str, str] | None = None, **corps: Any
) -> Response:
    return await client.post(f"/api/v1/ecrire{chemin}", json=corps, headers=entetes or {})


async def aidante(app: FastAPI, client: AsyncClient) -> dict[str, str]:
    return await equipe(app, await inscrire(client, "76 00 00 01", "Aidante"), "comptes:aide")


async def relier(app: FastAPI, jetons: dict[str, Any], chat: int) -> UUID:
    app.state.parametres.telegram_jeton = SecretStr("1:essai")
    app.state.parametres.telegram_bot = "EssaiBot"
    compte = UUID(jetons["utilisateur"]["id"])
    async with app.state.sessions() as session:
        session.add(LiaisonTelegram(utilisateur_id=compte, chat_id=chat, nom_telegram="Essai"))
        await session.commit()
    return compte


async def alertes(app: FastAPI, compte: UUID) -> list[str]:
    async with app.state.sessions() as session:
        return list(
            await session.scalars(
                select(MessageTelegram.texte).where(MessageTelegram.utilisateur_id == compte)
            )
        )


async def test_sans_compte(app: FastAPI, client: AsyncClient) -> None:
    ouverte = await ecrire(client, **SAISIE, telephone="76 12 34 56")
    assert ouverte.status_code == 201, ouverte.text
    cle, identifiant = ouverte.json()["cle"], ouverte.json()["id"]
    async with app.state.sessions() as session:
        gardee = (await session.execute(text("SELECT c::text FROM conversations c"))).scalar_one()
    assert cle not in gardee

    aide = await aidante(app, client)
    base = f"/api/v1/aide-messages/{identifiant}"
    [resume] = (await client.get("/api/v1/aide-messages", headers=aide)).json()
    assert (resume["a_traiter"], resume["apercu"]) == (True, SAISIE["texte"])
    lue = (await client.get(base, headers=aide)).json()
    assert (lue["telephone"], lue["avec_compte"]) == ("+22376123456", False)
    repondue = await client.post(f"{base}/reponse", json={"texte": "Oui."}, headers=aide)
    assert repondue.json()["a_traiter"] is False

    vue = (await ecrire(client, "/lecture", cle=cle)).json()
    assert [(m["equipe"], m["texte"]) for m in vue["messages"]] == [
        (False, SAISIE["texte"]),
        (True, "Oui."),
    ]
    assert "Aidante" not in str(vue)  # le visiteur lit « L'équipe »
    suite = await ecrire(client, "/suite", cle=cle, texte="Merci")
    assert len(suite.json()["messages"]) == 3
    [resume] = (await client.get("/api/v1/aide-messages", headers=aide)).json()
    assert resume["a_traiter"] is True
    classee = await client.post(f"{base}/classement", headers=aide)
    assert classee.json()["a_traiter"] is False

    assert (await ecrire(client, "/effacement", cle=cle)).status_code == 204
    assert (await ecrire(client, "/lecture", cle=cle)).status_code == 404


async def test_chacun_la_sienne(app: FastAPI, client: AsyncClient) -> None:
    awa = await inscrire(client)
    sira = await inscrire(client, "76 11 11 11", "Sira")
    ouverte = (await ecrire(client, "", entete(awa), **SAISIE)).json()
    lecture = {"id": ouverte["id"]}
    assert (await ecrire(client, "/lecture", entete(awa), **lecture)).status_code == 200
    for entetes in (entete(sira), None):
        for chemin, corps in (("/lecture", {}), ("/suite", {"texte": "x"}), ("/effacement", {})):
            refus = await ecrire(client, chemin, entetes, **lecture, **corps)
            assert refus.status_code == 404
    assert (await ecrire(client, "/lecture", cle="fausse")).status_code == 404
    assert (await ecrire(client, "/lecture")).status_code == 404
    listes = [
        (await client.get("/api/v1/ecrire/miennes", headers=entete(qui))).json()
        for qui in (awa, sira)
    ]
    assert [len(liste) for liste in listes] == [1, 0]
    assert (await client.get("/api/v1/ecrire/miennes")).status_code == 401


async def test_l_equipe_seulement(app: FastAPI, client: AsyncClient) -> None:
    awa = await inscrire(client)
    identifiant = (await ecrire(client, **SAISIE)).json()["id"]
    sans_code = await equipe(
        app, await inscrire(client, "76 00 00 02", "Sans code"), "comptes:aide", code=False
    )
    base = f"/api/v1/aide-messages/{identifiant}"
    for entetes, attendu in (({}, 401), (entete(awa), 403), (sans_code, 403)):
        for methode, chemin in (
            ("GET", "/api/v1/aide-messages"),
            ("GET", base),
            ("POST", f"{base}/reponse"),
            ("POST", f"{base}/classement"),
            ("DELETE", f"{base}/messages/{identifiant}"),
        ):
            corps = {"texte": "x"} if chemin.endswith("reponse") else None
            reponse = await client.request(methode, chemin, headers=entetes, json=corps)
            assert reponse.status_code == attendu, chemin


async def test_alertes_telegram(app: FastAPI, client: AsyncClient) -> None:
    """Une alerte par attente, sans nom ni texte ; la personne est prévenue de la réponse."""
    aidante_ = await inscrire(client, "76 00 00 01", "Aidante")
    aide = await equipe(app, aidante_, "comptes:aide")
    compte_aide = await relier(app, aidante_, 1)
    awa = await inscrire(client)
    compte_awa = await relier(app, awa, 2)
    identifiant = (await ecrire(client, "", entete(awa), **SAISIE)).json()["id"]
    await ecrire(client, "/suite", entete(awa), id=identifiant, texte="Et à Ségou ?")
    [alerte] = await alertes(app, compte_aide)
    assert SAISIE["nom"] not in alerte
    assert SAISIE["texte"] not in alerte
    for texte in ("Oui.", "À Ségou aussi."):
        await client.post(
            f"/api/v1/aide-messages/{identifiant}/reponse", json={"texte": texte}, headers=aide
        )
    [prevenue] = await alertes(app, compte_awa)
    assert "vous a répondu" in prevenue
    assert "Ségou" not in prevenue


async def test_effacer_un_texte_de_sante(app: FastAPI, client: AsyncClient) -> None:
    ouverte = (await ecrire(client, **{**SAISIE, "texte": "J'ai de la fièvre"})).json()
    aide = await aidante(app, client)
    message = ouverte["messages"][0]["id"]
    chemin = f"/api/v1/aide-messages/{ouverte['id']}/messages/{message}"
    effacee = await client.delete(chemin, headers=aide)
    assert effacee.json()["messages"][0]["texte"] == ""
    vue = (await ecrire(client, "/lecture", cle=ouverte["cle"])).json()
    assert (vue["messages"][0]["efface"], vue["messages"][0]["texte"]) == (True, "")
    async with app.state.sessions() as session:
        actions = list(await session.scalars(select(JournalAudit.action)))
        journal = (await session.execute(text("SELECT j::text FROM journal_audit j"))).scalars()
        assert "fièvre" not in "".join(journal)
    assert "conversation.texte_efface" in actions
    autre = (await ecrire(client, **SAISIE)).json()
    croise = f"/api/v1/aide-messages/{autre['id']}/messages/{message}"
    assert (await client.delete(croise, headers=aide)).status_code == 404


async def test_saisies_et_limite(client: AsyncClient) -> None:
    for corps in ({"texte": "  "}, {"sujet": "sante"}, {"telephone": "12"}, {"nom": ""}):
        assert (await ecrire(client, **{**SAISIE, **corps})).status_code == 422
    statuts = [(await ecrire(client, **SAISIE)).status_code for _ in range(12)]
    assert 429 in statuts


async def test_conservation_et_mes_donnees(app: FastAPI, client: AsyncClient) -> None:
    awa = await inscrire(client)
    await ecrire(client, "", entete(awa), **SAISIE)
    anonyme = (await ecrire(client, **SAISIE)).json()["cle"]
    donnees = (await client.get("/api/v1/auth/mes-donnees", headers=entete(awa))).json()
    assert [m["texte"] for m in donnees["messages_avec_l_equipe"]] == [SAISIE["texte"]]
    supprime = await client.post(
        "/api/v1/auth/suppression", json={"mot_de_passe": MOT_DE_PASSE}, headers=entete(awa)
    )
    assert supprime.status_code == 204
    async with app.state.sessions() as session:
        restantes = await session.execute(text("SELECT count(*) FROM conversations"))
        assert restantes.scalar_one() == 1
    sessions = app.state.sessions
    assert (await entretenir(sessions)).conversations == 0
    plus_tard = datetime.now(UTC) + timedelta(days=CONVERSATION_JOURS + 1)
    assert (await entretenir(sessions, plus_tard)).conversations == 1
    assert (await ecrire(client, "/lecture", cle=anonyme)).status_code == 404
