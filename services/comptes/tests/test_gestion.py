"""L'espace de gestion : l'équipe, ce que chacun publie seul, les tâches et les rappels."""

from typing import Any
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import select

from comptes.models import JournalAudit, LiaisonTelegram, MessageTelegram, Utilisateur
from comptes.outils import autoriser_publication

from .conftest import MOT_DE_PASSE, URL, entete, inscrire

API = "/api/v1/gestion"


async def _compte(
    app: FastAPI, client: AsyncClient, telephone: str, nom: str, *roles: str
) -> tuple[dict[str, str], str]:
    jetons = await inscrire(client, telephone, nom)
    identifiant = jetons["utilisateur"]["id"]
    async with app.state.sessions() as session:
        compte = await session.get(Utilisateur, UUID(identifiant))
        compte.roles = list(roles)
        await session.commit()
    return await _entrer(client, telephone), identifiant


async def _entrer(client: AsyncClient, telephone: str) -> dict[str, str]:
    reponse = await client.post(
        "/api/v1/auth/connexion", json={"telephone": telephone, "mot_de_passe": MOT_DE_PASSE}
    )
    assert reponse.status_code == 200, reponse.text
    return entete(reponse.json())


def _publie(entetes: dict[str, str]) -> Any:
    valeur = entetes["Authorization"].removeprefix("Bearer ")
    return jwt.decode(valeur, options={"verify_signature": False}).get("publie", [])


async def test_donner_puis_reprendre_le_droit(app: FastAPI, client: AsyncClient) -> None:
    direction, djibril = await _compte(app, client, "70 00 00 01", "Djibril", "admin")
    awa, awa_id = await _compte(app, client, "70 00 00 02", "Awa Traoré", "annuaire:verificateur")
    await inscrire(client, "70 00 00 03", "Une cliente")

    espace = (await client.get(API, headers=direction)).json()
    assert [p["nom"] for p in espace["equipe"]] == ["Awa Traoré", "Djibril"]
    assert espace["equipe"][0]["publications"] == [] == _publie(awa)  # par défaut, tout attend

    chemin = f"{API}/equipe/{awa_id}/publications"
    droits = {"publications": ["annuaire:fiche"]}
    assert (await client.put(chemin, json=droits, headers=awa)).status_code == 403
    inconnu = await client.put(chemin, json={"publications": ["autre"]}, headers=direction)
    assert inconnu.status_code == 422
    assert (await client.put(chemin, json=droits, headers=direction)).status_code == 200
    assert _publie(await _entrer(client, "70 00 00 02")) == ["annuaire:fiche"]
    await client.put(chemin, json={"publications": []}, headers=direction)
    assert _publie(await _entrer(client, "70 00 00 02")) == []

    async with app.state.sessions() as session:
        traces = list(
            await session.scalars(
                select(JournalAudit)
                .where(JournalAudit.action == "gestion.publications")
                .order_by(JournalAudit.id)
            )
        )
    assert [t.details["apres"] for t in traces] == [["annuaire:fiche"], []]
    assert {str(t.acteur_id) for t in traces} == {djibril}


async def test_taches(app: FastAPI, client: AsyncClient) -> None:
    direction, _ = await _compte(app, client, "70 00 00 01", "Djibril", "admin")
    awa, awa_id = await _compte(app, client, "70 00 00 02", "Awa Traoré", "annuaire:verificateur")
    moussa, _ = await _compte(app, client, "70 00 00 03", "Moussa", "formation:admin")
    saisie = {"compte_id": awa_id, "titre": "Appeler dix centres", "echeance": "2027-01-05"}
    assert (await client.post(f"{API}/taches", json=saisie, headers=awa)).status_code == 403
    inconnue = {**saisie, "compte_id": str(uuid4())}
    refus = await client.post(f"{API}/taches", json=inconnue, headers=direction)
    assert refus.status_code == 404
    tache = (await client.post(f"{API}/taches", json=saisie, headers=direction)).json()

    (sienne,) = (await client.get(f"{API}/taches/miennes", headers=awa)).json()
    assert sienne["titre"] == "Appeler dix centres"
    chemin = f"{API}/taches/{tache['id']}"
    assert (await client.post(f"{chemin}/fait", headers=moussa)).status_code == 404
    assert (await client.post(f"{chemin}/fait", headers=awa)).json()["fait_le"]
    espace = (await client.get(API, headers=direction)).json()
    assert espace["taches"][0]["fait_le"]
    donnees = (await client.get("/api/v1/auth/mes-donnees", headers=awa)).json()
    assert donnees["taches"][0]["titre"] == "Appeler dix centres"
    assert (await client.delete(chemin, headers=awa)).status_code == 403
    assert (await client.delete(chemin, headers=direction)).status_code == 204


async def test_rappeler(app: FastAPI, client: AsyncClient) -> None:
    app.state.parametres.telegram_jeton = SecretStr("123456:jeton-secret-du-bot")
    app.state.parametres.telegram_bot = "YasalEssaiBot"
    direction, _ = await _compte(app, client, "70 00 00 01", "Djibril", "admin")
    awa, awa_id = await _compte(app, client, "70 00 00 02", "Awa", "annuaire:verificateur")
    rappel = {"compte_id": awa_id, "objet": str(uuid4()), "texte": "Votre fiche attend."}
    assert (await client.post(f"{API}/rappels", json=rappel, headers=awa)).status_code == 403
    # Pas reliée au bot : rien ne part, l'écran propose WhatsApp.
    reponse = (await client.post(f"{API}/rappels", json=rappel, headers=direction)).json()
    assert (reponse["telegram"], reponse["telephone"]) == (False, "+22370000002")

    async with app.state.sessions() as session:
        session.add(LiaisonTelegram(utilisateur_id=UUID(awa_id), chat_id=42, nom_telegram="Awa"))
        await session.commit()
    reponse = (await client.post(f"{API}/rappels", json=rappel, headers=direction)).json()
    assert reponse["telegram"] is True
    async with app.state.sessions() as session:
        messages = list(await session.scalars(select(MessageTelegram.texte)))
    assert messages == ["Votre fiche attend."]
    assert list((await client.get(API, headers=direction)).json()["rappels"]) == [rappel["objet"]]


async def test_en_ligne_de_commande(app: FastAPI, client: AsyncClient) -> None:
    await inscrire(client, "70 00 00 02", "Awa")
    assert await autoriser_publication("70000002", ["annuaire:fiche"], database_url=URL) == [
        "annuaire:fiche"
    ]
    with pytest.raises(ValueError, match="Inconnu"):
        await autoriser_publication("70000002", ["autre"], database_url=URL)
    assert _publie(await _entrer(client, "70 00 00 02")) == ["annuaire:fiche"]
