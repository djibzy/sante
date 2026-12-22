import os
from io import BytesIO
from pathlib import Path

from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image

from .aides import EQUIPE, FICHE, appeler, commande, poser_photo, produit, vendeur
from .conftest import jeton


async def test_demande_et_decision(client: AsyncClient, voisins) -> None:
    await appeler(client, "POST", "/vendeur/boutiques", FICHE, None, 401)
    sans_regles = {**FICHE, "accepte_regles": False}
    await appeler(client, "POST", "/vendeur/boutiques", sans_regles, jeton(), 422)
    v = await vendeur(client, ouverte=False)
    decision = f"/equipe/boutiques/{v.id}/decision"
    await appeler(client, "POST", decision, {"statut": "ouverte"}, v.entetes, 403)
    await appeler(client, "POST", decision, {"statut": "refusee"}, EQUIPE, 422)
    refus = {"statut": "refusee", "motif": "Numéro injoignable"}
    await appeler(client, "POST", decision, refus, EQUIPE)
    assert voisins.messages[-1] == (
        v.compte,
        "Votre boutique Pharmacie du Fleuve n'est pas en vente : Numéro injoignable. "
        "https://marche.test/vendeur",
    )
    # Deux boutiques du même nom ont chacune leur adresse.
    assert (await vendeur(client)).boutique["slug"] == "pharmacie-du-fleuve-2"


async def test_une_boutique_verifiee_ne_change_pas_de_nom(client: AsyncClient) -> None:
    v = await vendeur(client)
    chemin = f"/vendeur/boutiques/{v.id}"
    await appeler(client, "PUT", chemin, {**FICHE, "nom": "Autre"}, v.entetes, 409)
    modifiee = await appeler(client, "PUT", chemin, {**FICHE, "horaires": "8 h à 21 h"}, v.entetes)
    assert modifiee["horaires"] == "8 h à 21 h"
    await appeler(client, "PUT", chemin, FICHE, jeton(), 404)


async def test_aucun_medicament(client: AsyncClient) -> None:
    v = await vendeur(client)
    chemin = f"/vendeur/boutiques/{v.id}/produits"
    for nom in ("Paracétamol 500 mg", "PARACETAMOL", "Coartem adulte"):
        corps = {"nom": nom, "categorie": "premiers-soins", "prix": 500}
        await appeler(client, "POST", chemin, corps, v.entetes, 422)
    p = await produit(client, v)
    corps = {"nom": "Pansements et ibuprofène", "categorie": "premiers-soins", "prix": 500}
    await appeler(client, "PUT", f"/vendeur/produits/{p['id']}", corps, v.entetes, 422)


async def test_import_d_un_tableau(client: AsyncClient) -> None:
    v = await vendeur(client)
    await produit(client, v, nom="Pansements", prix=1000)
    contenu = (
        "Nom;Prix;Stock;Rayon;Description\n"
        "pansements;1 500 F;32;Premiers soins;\n"
        "Biberon 250 ml;2\u202f500;14;bébé;Sans BPA\n"
        "Amoxicilline;500;3;Premiers soins;\n"
        "Savon;gratuit;;Hygiène;\n"
        ";;;;\n"
        "Gourde;4500;;Jardin;\n"
    )
    bilan = await appeler(
        client,
        "POST",
        f"/vendeur/boutiques/{v.id}/import",
        None,
        v.entetes,
        files={"fichier": ("produits.csv", contenu.encode("cp1252", errors="ignore"))},
    )
    assert (bilan["crees"], bilan["modifies"]) == (1, 1)
    assert bilan["erreurs"] == [
        "Ligne 4 : un médicament ne se vend pas en ligne",
        "Ligne 5 : vérifiez prix",
        "Ligne 7 : vérifiez rayon",
    ]
    siens = await appeler(client, "GET", f"/vendeur/boutiques/{v.id}/produits", None, v.entetes)
    assert {p["nom"]: (p["prix"], p["stock"]) for p in siens} == {
        "Pansements": (1500, 32),
        "Biberon 250 ml": (2500, 14),
    }


async def test_photo_reencodee_et_remplacee(app: FastAPI, client: AsyncClient) -> None:
    v = await vendeur(client)
    p = await produit(client, v)
    tampon = BytesIO()
    Image.new("RGB", (3000, 1500), "red").save(tampon, "JPEG")
    chemin = f"/vendeur/produits/{p['id']}/photo"
    dossier = Path(app.state.parametres.dossier_medias)
    for _ in range(2):
        fichiers = {"fichier": ("photo.jpg", tampon.getvalue())}
        vue = await appeler(client, "POST", chemin, None, v.entetes, files=fichiers)
    assert len(os.listdir(dossier)) == 1  # l'ancienne est effacée
    servie = await client.get(vue["photo"])
    assert servie.headers["content-type"] == "image/webp"
    assert Image.open(BytesIO(servie.content)).size == (1200, 600)
    faux = {"fichier": ("photo.jpg", b"<svg onload=alert(1)>")}
    await appeler(client, "POST", chemin, None, v.entetes, 422, files=faux)


async def test_pas_de_vente_sans_photo(client: AsyncClient) -> None:
    v = await vendeur(client)
    p = await produit(client, v, avec_photo=False)
    assert (await appeler(client, "GET", "/produits"))["total"] == 0
    await appeler(client, "GET", f"/produits/{p['id']}", attendu=404)
    await appeler(client, "POST", "/commandes", commande(2000, (p, 1)), attendu=409)

    await poser_photo(client, v, p["id"])
    assert (await appeler(client, "GET", "/produits"))["total"] == 1
    await appeler(client, "POST", "/commandes", commande(2000, (p, 1)), attendu=201)
