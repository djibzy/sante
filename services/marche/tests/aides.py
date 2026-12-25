"""Raccourcis : une boutique ouverte, un produit, une commande."""

import secrets
from io import BytesIO
from typing import Any
from uuid import uuid4

from httpx import AsyncClient
from PIL import Image

from .conftest import jeton

EQUIPE = jeton(["marche:admin"], nom="Équipe")
FICHE = {
    "nom": "Pharmacie du Fleuve",
    "type": "pharmacie",
    "quartier": "Kalaban Coura",
    "telephone": "76 12 34 56",
    "frais_livraison": 500,
    "delai_livraison": "25 min",
    "accepte_regles": True,
}


async def appeler(
    client: AsyncClient,
    methode: str,
    chemin: str,
    corps: dict[str, Any] | None = None,
    entetes: dict[str, str] | None = None,
    attendu: int = 200,
    **autres: Any,
) -> Any:
    reponse = await client.request(
        methode, f"/api/v1{chemin}", json=corps, headers=entetes, **autres
    )
    assert reponse.status_code == attendu, reponse.text
    return reponse.json() if reponse.content else None


class Vendeur:
    def __init__(self, compte: str, entetes: dict[str, str], boutique: dict[str, Any]) -> None:
        self.compte, self.entetes, self.boutique = compte, entetes, boutique
        self.id = boutique["id"]


async def vendeur(
    client: AsyncClient, *, ouverte: bool = True, relecture: bool = False, **fiche: Any
) -> Vendeur:
    """Sans ``relecture`` : une boutique de confiance, ses produits se vendent dès la photo."""
    compte = str(uuid4())
    entetes = jeton(compte=compte)
    boutique = await appeler(client, "POST", "/vendeur/boutiques", {**FICHE, **fiche}, entetes, 201)
    if not relecture:
        controle = f"/equipe/boutiques/{boutique['id']}/controle"
        await appeler(client, "PUT", controle, {"relecture": False}, EQUIPE)
    if ouverte:
        await appeler(
            client,
            "POST",
            f"/equipe/boutiques/{boutique['id']}/decision",
            {"statut": "ouverte", "est_verifiee": True},
            EQUIPE,
        )
    return Vendeur(compte, entetes, boutique)


async def poser_photo(client: AsyncClient, tenu_par: Vendeur, produit_id: str) -> dict[str, Any]:
    tampon = BytesIO()
    Image.new("RGB", (8, 8), "white").save(tampon, "JPEG")
    fichiers = {"fichier": ("photo.jpg", tampon.getvalue())}
    vue: dict[str, Any] = await appeler(
        client,
        "POST",
        f"/vendeur/produits/{produit_id}/photo",
        entetes=tenu_par.entetes,
        files=fichiers,
    )
    return vue


async def produit(
    client: AsyncClient, tenu_par: Vendeur, *, avec_photo: bool = True, **autres: Any
) -> dict[str, Any]:
    corps = {"nom": "Pansements", "categorie": "premiers-soins", "prix": 1500, **autres}
    ajoute: dict[str, Any] = await appeler(
        client, "POST", f"/vendeur/boutiques/{tenu_par.id}/produits", corps, tenu_par.entetes, 201
    )
    return await poser_photo(client, tenu_par, ajoute["id"]) if avec_photo else ajoute


def commande(total: int, *lignes: tuple[dict[str, Any], int], **autres: Any) -> dict[str, Any]:
    return {
        "lignes": [{"produit_id": p["id"], "quantite": n} for p, n in lignes],
        "cle": secrets.token_hex(16),
        "nom": "Awa Traoré",
        "telephone": "70 11 22 33",
        "mode": "livraison",
        "adresse": "Kalaban Coura, rue 210, près de la mosquée",
        "paiement": "orange_money",
        "total_attendu": total,
        **autres,
    }
