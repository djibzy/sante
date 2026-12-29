"""La simulation de Bibou : chacun voit son écran, et rien ne touche aux vraies ventes."""

from datetime import timedelta
from io import BytesIO
from typing import Any

import jwt
from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image
from sqlalchemy import func, select

from boutique.models import Commande, JournalAudit, LigneCommande, Notification, Produit
from socle.personnages import PERSONNAGES, personnage
from socle.simulation import revendications

from .aides import commander, ligne
from .conftest import CLE, jeton


def comme(cle: str) -> dict[str, str]:
    p = personnage("boutique", cle)
    assert p is not None
    contenu = revendications(p, emetteur="comptes", duree=timedelta(minutes=15))
    return {"Authorization": f"Bearer {jwt.encode(contenu, CLE, algorithm='EdDSA')}"}


async def lire(client: AsyncClient, chemin: str, qui: str) -> Any:
    reponse = await client.get(f"/api/v1{chemin}", headers=comme(qui))
    assert reponse.status_code == 200, f"{qui} {chemin} : {reponse.text}"
    return reponse.json()


async def compter(app: FastAPI) -> list[int]:
    async with app.state.sessions() as session:
        return [
            await session.scalar(select(func.count()).select_from(m)) or 0
            for m in (Produit, Commande, LigneCommande, Notification, JournalAudit)
        ]


async def test_commander_puis_traiter_sans_effet_reel(app: FastAPI, client: AsyncClient) -> None:
    vraie = await commander(client, [await ligne(client, "blouse-medicale-brodee", "M")])
    avant = await compter(app)
    remis = await client.post("/api/v1/simulation/recommencer", headers=comme("gestion"))
    assert remis.status_code == 204

    # Le client voit ses commandes d'exemple ; il commande une gourde qu'il a dessinée.
    siennes = await lire(client, "/mes-commandes", "client")
    assert len(siennes) == 4
    fiche = await lire(client, "/produits/gourde-a-votre-nom", "client")
    creation = {
        "outil": "mockups",
        "modele": "mockups:gourde",
        "resume": ["Gourde"],
        "etat": {"produit": "gourde", "P": {"gourde": {"el": []}}},
    }
    article = await lire(client, "/creations/article?modele=mockups:gourde", "visiteur")
    assert article["produit"]["id"] == fiche["id"]
    demande = await client.post(
        "/api/v1/devis",
        json={
            "etablissement": "Essai",
            "client": {"nom": "Essai", "telephone": "76 00 11 22"},
            "lignes": [{"produit_id": fiche["id"], "quantite": 2, "creation": creation}],
        },
        headers=comme("client"),
    )
    assert demande.status_code == 201, demande.text
    reference = demande.json()["commande"]["reference"]
    assert len(await lire(client, "/mes-commandes", "client")) == 5

    # La gestion de la simulation la reçoit, avec le dessin.
    vue = await lire(client, f"/admin/commandes/{reference}", "gestion")
    assert vue["lignes"][0]["creation"]["modele"] == "mockups:gourde"

    # Rien n'a bougé dans la vraie boutique, et aucun message n'attend de partir.
    assert await compter(app) == avant
    vraies = await client.get("/api/v1/admin/commandes", headers=jeton(["boutique:admin"]))
    assert vraie["commande"]["reference"] in vraies.text and "Cabinet Exemple" not in vraies.text
    assert (await client.get("/api/v1/produits/gourde-a-votre-nom")).status_code == 404


async def test_chaque_personnage_a_son_ecran(client: AsyncClient) -> None:
    confiees = await lire(client, "/partenaire/commandes", "partenaire")
    assert len(confiees) == 1 and confiees[0]["ordres"]
    assert "+1303" not in str(confiees)  # le partenaire ne voit pas le numéro du client
    assert await lire(client, "/atelier/ordres", "atelier")
    assert (await lire(client, "/admin/articles-du-kit", "gestion"))["a_verifier"] > 0
    # Le soignant vérifié paie le prix professionnel, au panier.
    kit = await lire(client, "/produits/kit-hygiene", "visiteur")
    prix = {}
    for qui in ("visiteur", "professionnel"):
        chiffre = await client.post(
            "/api/v1/panier/chiffrage",
            json={"lignes": [{"produit_id": kit["id"], "quantite": 1}]},
            headers=comme(qui),
        )
        assert chiffre.status_code == 200, chiffre.text
        prix[qui] = chiffre.json()["sous_total"]
    assert prix["professionnel"] < prix["visiteur"]
    refuse = await client.get("/api/v1/admin/commandes", headers=comme("client"))
    assert refuse.status_code == 403
    assert len([p for p in PERSONNAGES if p.outil == "boutique"]) == 6


async def test_une_photo_de_la_simulation_a_son_dossier(client: AsyncClient) -> None:
    tampon = BytesIO()
    Image.new("RGB", (900, 900), "#cfe3d6").save(tampon, "PNG")
    fiche = await lire(client, "/produits/gourde-a-votre-nom", "gestion")
    envoi = await client.post(
        f"/api/v1/admin/produits/{fiche['id']}/photos",
        files={"fichier": ("photo.png", tampon.getvalue(), "image/png")},
        data={"texte_alternatif": "Gourde"},
        headers=comme("gestion"),
    )
    assert envoi.status_code in (200, 201), envoi.text
    adresse = envoi.json()["images"][-1]["url"]
    assert adresse.startswith("/medias/simulation/")
    assert (await client.get(adresse)).status_code == 200
