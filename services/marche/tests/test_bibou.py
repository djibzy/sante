from typing import Any
from uuid import uuid4

from fastapi import FastAPI
from httpx import AsyncClient

from marche import taches

from .aides import EQUIPE, FICHE, appeler, commande
from .conftest import jeton


def fiche(slug: str, **autres: Any) -> dict[str, Any]:
    return {
        "id": str(uuid4()),
        "slug": slug,
        "nom": slug.capitalize(),
        "resume": "",
        "description": "Coupe droite",
        "rayon_slug": "tuniques",
        "vendable_en_ligne": True,
        "prix_public": 9000,
        "image": {"url": "/medias/produits/a.webp"},
        "variantes": [],
        "acompte_toujours": False,
        "en_tete": None,
        "est_essai": False,
        **autres,
    }


async def test_les_produits_de_bibou_se_vendent_ici(client: AsyncClient, voisins) -> None:
    tailles = [
        {"id": "s", "libelle": "Taille S", "prix": 9000, "disponibilite": "epuise"},
        {"id": "m", "libelle": "Taille M", "prix": 9500},
    ]
    voisins.fiches = [
        fiche("tunique", variantes=tailles),
        fiche("tensiometre", rayon_slug="materiel-medical", prix_public=18000),
        fiche("blouse-brodee", acompte_toujours=True),
        fiche("ordonnancier", en_tete={"champs": []}),
        fiche("medicament", vendable_en_ligne=False, prix_public=None),
    ]
    equipe_bibou = jeton(["boutique:admin"])
    await appeler(client, "POST", "/equipe/bibou", None, equipe_bibou, 403)
    bilan = await appeler(client, "POST", "/equipe/bibou", None, EQUIPE)
    assert bilan == {"en_vente": 2, "ecartes": 2}

    # Rien n'est en vente avant que l'équipe ait donné un numéro et ouvert la boutique.
    assert (await appeler(client, "GET", "/produits"))["total"] == 0
    boutique = (await appeler(client, "GET", "/vendeur/boutiques", None, equipe_bibou))[0]
    decision = f"/equipe/boutiques/{boutique['id']}/decision"
    await appeler(client, "POST", decision, {"statut": "ouverte"}, EQUIPE, 409)
    reglee = {**FICHE, "nom": "Bibou", "type": "materiel", "frais_livraison": 1000}
    chemin = f"/vendeur/boutiques/{boutique['id']}"
    await appeler(client, "PUT", chemin, reglee, equipe_bibou)
    ouverture = {"statut": "ouverte", "est_verifiee": True}
    await appeler(client, "POST", decision, ouverture, EQUIPE)

    page = await appeler(client, "GET", "/produits", params={"tri": "prix_croissant"})
    tunique, tensiometre = page["elements"]
    assert tunique["photo"] == "https://boutique.test/medias/produits/a.webp"
    assert (tunique["categorie"], tensiometre["categorie"]) == ("tenues", "materiel-pro")

    def ligne(choix: str | None) -> dict[str, Any]:
        return {"produit_id": tunique["id"], "quantite": 1, "choix": choix}

    for choix, probleme in ((None, "Choisissez"), ("xl", "Choisissez"), ("s", "Épuisé")):
        panier = await appeler(client, "POST", "/panier", {"lignes": [ligne(choix)]})
        assert probleme in panier["parts"][0]["lignes"][0]["probleme"]
    corps = {**commande(10500), "lignes": [ligne("m")]}
    passee = await appeler(client, "POST", "/commandes", corps, None, 201)
    assert passee["parts"][0]["lignes"][0]["choix"] == "Taille M"
    recues = await appeler(client, "GET", f"{chemin}/commandes", None, equipe_bibou)
    assert recues[0]["reference"] == passee["reference"]

    # Le catalogue se modifie dans Bibou ; ici, on peut seulement masquer un article.
    saisie = {"nom": "Autre", "categorie": "tenues", "prix": 1, "est_visible": False}
    produit = f"/vendeur/produits/{tensiometre['id']}"
    masque = await appeler(client, "PUT", produit, saisie, equipe_bibou)
    assert masque["nom"] == "Tensiometre" and masque["prix"] == 18000
    await appeler(client, "DELETE", produit, None, equipe_bibou, 409)


async def test_un_article_retire_de_bibou_sort_d_ici(
    app: FastAPI, client: AsyncClient, voisins
) -> None:
    voisins.fiches = [fiche("tunique"), fiche("pantalon")]
    await appeler(client, "POST", "/equipe/bibou", None, EQUIPE)
    boutique = (await appeler(client, "GET", "/equipe/boutiques", None, EQUIPE))[0]
    produits = f"/vendeur/boutiques/{boutique['id']}/produits"

    async def disponibles() -> list[str]:
        siens = await appeler(client, "GET", produits, None, EQUIPE)
        return [p["nom"] for p in siens if p["est_disponible"]]

    voisins.en_panne = True
    await appeler(client, "POST", "/equipe/bibou", None, EQUIPE, 503)
    await taches.passer(app.state.sessions, app.state.parametres, None)
    assert await disponibles() == ["Pantalon", "Tunique"]
    voisins.en_panne = False
    del voisins.fiches[0]
    await taches.passer(app.state.sessions, app.state.parametres, None)
    assert await disponibles() == ["Pantalon"]
