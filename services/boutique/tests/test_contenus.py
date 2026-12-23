"""Questions, coffrets et messages vocaux gérés par l'équipe ; visites et marge."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient

from .aides import avancer, fiche, ligne
from .conftest import jeton

ADMIN = jeton(["boutique:admin"])
AUJOURD_HUI = str(datetime.now(UTC).date())
MP3 = b"ID3\x04\x00" + b"\x00" * 400


async def test_questions(client: AsyncClient) -> None:
    corps = {"groupe": "Commander", "question": "Livrez-vous à Kayes ?", "reponse": "Oui, bientôt."}
    creee = await client.post("/api/v1/admin/questions", json=corps, headers=ADMIN)
    assert creee.status_code == 201, creee.text
    cachee = {**corps, "cle": "delais", "est_visible": False}
    assert (
        await client.post("/api/v1/admin/questions", json=cachee, headers=ADMIN)
    ).status_code == 201
    double = await client.post("/api/v1/admin/questions", json=cachee, headers=ADMIN)
    assert double.status_code == 409
    publiques = (await client.get("/api/v1/questions")).json()
    assert [q["question"] for q in publiques["questions"]] == ["Livrez-vous à Kayes ?"]
    assert publiques["masquees"] == ["delais"]
    chemin = f"/api/v1/admin/questions/{creee.json()['id']}"
    corrigee = await client.put(chemin, json={**corps, "reponse": "Oui."}, headers=ADMIN)
    assert corrigee.json()["reponse"] == "Oui."
    assert (await client.delete(chemin, headers=ADMIN)).status_code == 204
    assert (await client.get("/api/v1/questions")).json()["questions"] == []
    assert (await client.post("/api/v1/admin/questions", json=corps)).status_code == 401


async def test_coffrets(client: AsyncClient) -> None:
    corps: dict[str, Any] = {
        "nom": "Le coffret du soir",
        "texte": "Un calot et une trousse.",
        "teinte": "rose",
        "articles": ["calot-brode", "trousse-du-soignant"],
    }
    creee = await client.post("/api/v1/admin/coffrets", json=corps, headers=ADMIN)
    assert creee.status_code == 201, creee.text
    inconnu = await client.post(
        "/api/v1/admin/coffrets",
        json={**corps, "articles": ["calot-brode", "jamais-vu"]},
        headers=ADMIN,
    )
    assert inconnu.status_code == 422 and "jamais-vu" in inconnu.json()["detail"]
    # Un article délivré par le pharmacien ne se met pas dans un coffret.
    pharma = await client.post(
        "/api/v1/admin/coffrets",
        json={**corps, "articles": ["calot-brode", "gants-steriles"]},
        headers=ADMIN,
    )
    assert pharma.status_code == 422
    chemin = f"/api/v1/admin/coffrets/{creee.json()['id']}"
    await client.put(chemin, json={**corps, "est_visible": False}, headers=ADMIN)
    assert (await client.get("/api/v1/coffrets")).json() == {"coffrets": [], "masques": []}
    assert len((await client.get("/api/v1/admin/coffrets", headers=ADMIN)).json()) == 1


async def test_messages_vocaux(app: FastAPI, client: AsyncClient) -> None:
    chemin = "/api/v1/admin/messages-vocaux/accueil"

    async def envoyer(contenu: bytes) -> Any:
        return await client.put(
            chemin, files={"fichier": ("x.mp3", contenu, "audio/mpeg")}, headers=ADMIN
        )

    assert (await envoyer(b"<script>alert(1)</script>")).status_code == 422
    assert (await envoyer(MP3 + b"\x00" * 3 * 1024 * 1024)).status_code == 413
    premier = (await envoyer(MP3)).json()["accueil"]
    assert (await client.get("/api/v1/reglages")).json()["messages_vocaux"] == {"accueil": premier}
    lu = await client.get(premier)
    assert lu.content == MP3 and lu.headers["content-type"] == "audio/mpeg"
    second = (await envoyer(b"OggS" + b"\x00" * 100)).json()["accueil"]
    assert second.endswith(".ogg")
    dossier = Path(app.state.parametres.dossier_medias) / "audio"
    assert [f.name for f in dossier.iterdir()] == [second.rsplit("/", 1)[1]]  # l'ancien est effacé
    assert (await client.delete(chemin, headers=ADMIN)).json() == {}
    assert list(dossier.iterdir()) == []


async def test_visites_comptees_sans_suivre_personne(client: AsyncClient) -> None:
    async def visite(page: str, nature: str = "vue") -> int:
        reponse = await client.post("/api/v1/visites", params={"page": page, "nature": nature})
        return reponse.status_code

    for page in ("etape:visite", "etape:visite", "etape:fiche", "accueil", "accueil"):
        assert await visite(page) == 204
    assert await visite("produit:kit-hygiene") == 204
    assert await visite("produit:kit-hygiene", "sortie") == 204
    assert await visite("produit:invente") == 204 and await visite("n'importe quoi") == 204
    assert await visite("accueil", "autre") == 422
    tableau = (
        await client.get(
            "/api/v1/admin/tableau-de-bord",
            params={"du": AUJOURD_HUI, "au": AUJOURD_HUI},
            headers=ADMIN,
        )
    ).json()["frequentation"]
    assert [e["nombre"] for e in tableau["etapes"]] == [2, 1, 0, 0, 0]
    assert [(p["page"], p["vues"], p["sorties"]) for p in tableau["pages"]] == [
        ("accueil", 2, 0),
        ("produit:kit-hygiene", 1, 1),
    ]


async def test_marge(client: AsyncClient) -> None:
    kit = await fiche(client, "kit-hygiene")
    change = await client.patch(
        f"/api/v1/admin/produits/{kit['id']}", json={"prix_revient": 4_000}, headers=ADMIN
    )
    assert change.status_code == 200, change.text
    gestion = await client.get(f"/api/v1/admin/produits/{kit['id']}", headers=ADMIN)
    assert gestion.json()["prix_revient"] == 4_000
    assert "prix_revient" not in await fiche(client, "kit-hygiene")
    await client.post(
        "/api/v1/admin/codes-promo",
        json={"code": "MOINS10", "libelle": "Essai", "nature": "pourcentage", "valeur": 10},
        headers=ADMIN,
    )
    lignes = [
        await ligne(client, "kit-hygiene", quantite=2),
        await ligne(client, "trousse-du-soignant"),
    ]
    creee = await client.post(
        "/api/v1/commandes",
        json={
            "client": {"nom": "Awa", "telephone": "76 12 34 56"},
            "livraison": {"mode": "retrait"},
            "lignes": lignes,
            "code_promo": "MOINS10",
        },
    )
    reference = creee.json()["commande"]["reference"]
    # Le coût change ensuite : la commande garde celui du jour où elle a été passée.
    await client.patch(
        f"/api/v1/admin/produits/{kit['id']}", json={"prix_revient": 7_000}, headers=ADMIN
    )
    await avancer(client, reference, ADMIN, "confirmee", "prete", "livree")
    tableau = await client.get(
        "/api/v1/admin/tableau-de-bord",
        params={"du": AUJOURD_HUI, "au": AUJOURD_HUI},
        headers=ADMIN,
    )
    marge = tableau.json()["marge"]
    assert (marge["ventes"], marge["cout"], marge["marge"]) == (13_500, 8_000, 5_500)
    assert marge["pieces_sans_cout"] == 1
