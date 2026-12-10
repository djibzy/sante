"""Page « Nous contacter » et liens des réseaux sociaux."""

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from boutique.models import JournalAudit

from .conftest import jeton
from .test_equipe import GERANT

DEMANDE = {
    "nom": "  Awa   Traoré ",
    "telephone": "76 00 00 00",
    "objet": "commande",
    "reference": " bb-2026-0001 ",
    "message": "Où en est ma commande ?",
}


async def test_un_client_laisse_un_message_que_l_equipe_traite(
    app: FastAPI, client: AsyncClient
) -> None:
    recu = await client.post("/api/v1/contact", json=DEMANDE)
    assert recu.status_code == 201, recu.text

    page = (await client.get("/api/v1/admin/contact", headers=GERANT)).json()
    assert page["a_traiter"] == 1
    (demande,) = page["elements"]
    assert (demande["nom"], demande["telephone"], demande["reference"]) == (
        "Awa Traoré",
        "+22376000000",
        "BB-2026-0001",
    )
    assert demande["libelle_objet"] == "Ma commande"

    traitee = await client.post(f"/api/v1/admin/contact/{demande['id']}/traitee", headers=GERANT)
    assert traitee.status_code == 200 and traitee.json()["traitee_le"]
    # Une seconde fois : rien ne change, rien n'est journalisé de plus.
    await client.post(f"/api/v1/admin/contact/{demande['id']}/traitee", headers=GERANT)

    restantes = (await client.get("/api/v1/admin/contact", headers=GERANT)).json()
    assert (restantes["a_traiter"], restantes["elements"]) == (0, [])
    toutes = await client.get("/api/v1/admin/contact?toutes=true", headers=GERANT)
    assert len(toutes.json()["elements"]) == 1

    async with app.state.sessions() as session:
        journal = list(await session.scalars(select(JournalAudit)))
    actions = sorted(j.action for j in journal if j.action.startswith("contact."))
    assert actions == ["contact.recu", "contact.traitee"]
    # Le journal ne garde jamais le message.
    assert all("message" not in (j.details or {}) for j in journal)


async def test_formulaire_refuse_et_droits(client: AsyncClient) -> None:
    for corps in (
        DEMANDE | {"telephone": "12"},
        DEMANDE | {"objet": "ordonnance"},
        DEMANDE | {"message": "ok"},
    ):
        assert (await client.post("/api/v1/contact", json=corps)).status_code == 422
    assert (await client.get("/api/v1/admin/contact", headers=jeton())).status_code == 403
    assert (await client.get("/api/v1/admin/contact")).status_code == 401
    inconnue = "/api/v1/admin/contact/0190a000-0000-7000-8000-000000000000/traitee"
    assert (await client.post(inconnue, headers=GERANT)).status_code == 404


async def test_le_formulaire_a_un_debit_limite(client: AsyncClient) -> None:
    for _ in range(8):
        assert (await client.post("/api/v1/contact", json=DEMANDE)).status_code == 201
    assert (await client.post("/api/v1/contact", json=DEMANDE)).status_code == 429


RESEAUX = "/api/v1/admin/reglages/reseaux"


async def test_liens_des_reseaux_sociaux(app: FastAPI, client: AsyncClient) -> None:
    assert (await client.get("/api/v1/reglages")).json()["reseaux"]["instagram"] is None
    regle = await client.put(
        RESEAUX,
        json={"instagram": "instagram.com/bibou.ml", "facebook": "https://www.facebook.com/bibou"},
        headers=GERANT,
    )
    assert regle.status_code == 200, regle.text
    reseaux = (await client.get("/api/v1/reglages")).json()["reseaux"]
    assert reseaux["instagram"] == "https://instagram.com/bibou.ml"
    assert reseaux["facebook"] == "https://www.facebook.com/bibou"
    assert reseaux["tiktok"] is None

    for mauvais in (
        {"instagram": "https://instagram.com.exemple.net/bibou"},
        {"facebook": "javascript:alert(1)"},
        {"tiktok": "https://moi@tiktok.com/@bibou"},
        {"youtube": "https://autre-site.ml/bibou"},
    ):
        assert (await client.put(RESEAUX, json=mauvais, headers=GERANT)).status_code == 422
    assert (await client.put(RESEAUX, json={}, headers=jeton())).status_code == 403

    # Tout effacer : plus aucun lien montré.
    await client.put(RESEAUX, json={}, headers=GERANT)
    assert set((await client.get("/api/v1/reglages")).json()["reseaux"].values()) == {None}
    async with app.state.sessions() as session:
        actions = list(await session.scalars(select(JournalAudit.action)))
    assert actions.count("reglages.reseaux") == 2


COORDONNEES = "/api/v1/admin/reglages/coordonnees"


async def test_adresse_horaires_et_itineraire(app: FastAPI, client: AsyncClient) -> None:
    assert (await client.get("/api/v1/reglages")).json()["coordonnees"]["itineraire"] is None
    regle = await client.put(
        COORDONNEES,
        json={
            "adresse": "  Hamdallaye   ACI 2000, Bamako ",
            "horaires": "Du lundi au samedi, de 9 h à 18 h",
            "itineraire": "maps.app.goo.gl/AbCd123",
        },
        headers=GERANT,
    )
    assert regle.status_code == 200, regle.text
    lieu = (await client.get("/api/v1/reglages")).json()["coordonnees"]
    assert lieu == {
        "adresse": "Hamdallaye ACI 2000, Bamako",
        "horaires": "Du lundi au samedi, de 9 h à 18 h",
        "itineraire": "https://maps.app.goo.gl/AbCd123",
    }
    google = {"itineraire": "https://www.google.com/maps/place/Bamako"}
    assert (await client.put(COORDONNEES, json=google, headers=GERANT)).status_code == 200
    for mauvais in (
        "https://www.google.com/search?q=bibou",
        "https://maps.exemple.ml/bibou",
        "javascript:alert(1)",
    ):
        refus = await client.put(COORDONNEES, json={"itineraire": mauvais}, headers=GERANT)
        assert refus.status_code == 422, mauvais
    assert (await client.put(COORDONNEES, json={}, headers=jeton())).status_code == 403
    async with app.state.sessions() as session:
        actions = list(await session.scalars(select(JournalAudit.action)))
    assert actions.count("reglages.coordonnees") == 2
