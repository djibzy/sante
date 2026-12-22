"""Aides à la vente : stock restant sur la fiche, articles qui vont ensemble, suggestions."""

from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import SecretStr

from tests.aides import commander, fiche, ligne
from tests.conftest import jeton

ADMIN = jeton(["boutique:admin"])


async def mouvement(
    client: AsyncClient, slug: str, quantite: int, taille: str | None = None
) -> None:
    produit = await fiche(client, slug)
    variante = (
        next(v["id"] for v in produit["variantes"] if v["taille"] == taille) if taille else None
    )
    reponse = await client.post(
        "/api/v1/admin/stock/mouvements",
        json={
            "produit_id": produit["id"],
            "variante_id": variante,
            "quantite": quantite,
            "motif": "reception",
        },
        headers=ADMIN,
    )
    assert reponse.status_code == 201, reponse.text


def stock(donnees: dict[str, Any]) -> tuple[str | None, int | None]:
    return donnees["disponibilite"], donnees["restant"]


async def test_stock_non_tenu_rien_n_est_annonce(client: AsyncClient) -> None:
    # Aucun inventaire saisi : pas de faux « épuisé ».
    assert stock(await fiche(client, "thermometre-digital")) == (None, None)
    # Brodé à l'atelier : pas de stock du tout.
    blouse = await fiche(client, "blouse-medicale-brodee")
    assert {stock(v) for v in blouse["variantes"]} == {(None, None)}


async def test_plus_que_trois_puis_epuise_puis_en_stock(client: AsyncClient) -> None:
    await mouvement(client, "thermometre-digital", 3)
    assert stock(await fiche(client, "thermometre-digital")) == ("peu", 3)

    # Une commande confirmée réserve ses pièces : elles ne sont plus à vendre.
    creee = await commander(client, [await ligne(client, "thermometre-digital", quantite=3)])
    reponse = await client.post(
        f"/api/v1/admin/commandes/{creee['commande']['reference']}/statut",
        json={"statut": "confirmee"},
        headers=ADMIN,
    )
    assert reponse.status_code == 200, reponse.text
    assert stock(await fiche(client, "thermometre-digital")) == ("epuise", None)

    # Au-delà de cinq pièces, le nombre n'est pas montré.
    await mouvement(client, "thermometre-digital", 20)
    assert stock(await fiche(client, "thermometre-digital")) == ("en_stock", None)


async def test_stock_par_taille(client: AsyncClient) -> None:
    await mouvement(client, "pantalon-unisexe", 2, taille="M")
    pantalon = await fiche(client, "pantalon-unisexe")
    par_variante = {v["id"]: stock(v) for v in pantalon["variantes"]}
    taille_m = [v["id"] for v in pantalon["variantes"] if v["taille"] == "M"]

    assert {par_variante[i] for i in taille_m} <= {("peu", 2), ("epuise", None)}
    assert ("peu", 2) in {par_variante[i] for i in taille_m}
    assert {s for i, s in par_variante.items() if i not in taille_m} == {("epuise", None)}
    assert stock(pantalon) == (None, None)  # au niveau du produit : seulement sans variante


async def test_souvent_pris_ensemble(client: AsyncClient) -> None:
    wax = (await client.get("/api/v1/produits/tunique-wax/complements")).json()
    slugs = [p["slug"] for p in wax]
    assert slugs[0] == "calot-wax"  # même collection, autre rayon
    assert "tunique-col-v" not in slugs  # même rayon : pas un complément
    assert len(slugs) <= 4
    assert all(p["vendable_en_ligne"] and p["prix_public"] for p in wax)

    pantalon = (await client.get("/api/v1/produits/pantalon-unisexe/complements")).json()
    rayons = [p["rayon_slug"] for p in pantalon]
    assert "pantalons" not in rayons
    assert len(set(rayons)) == len(rayons)  # un par rayon d'abord : une tenue complète
    assert pantalon[0]["collection"] == "Essentielle"

    absent = await client.get("/api/v1/produits/inconnu/complements")
    assert absent.status_code == 404


async def test_suggestions_de_recherche(client: AsyncClient) -> None:
    reponse = (await client.get("/api/v1/suggestions", params={"q": "blou"})).json()
    noms = [p["nom"] for p in reponse["produits"]]
    assert len(noms) == 5 and reponse["total"] >= 5
    assert all(nom.startswith("Blouse") for nom in noms)
    assert [r["slug"] for r in reponse["rayons"]] == ["blouses-medicales"]

    # Le nom qui commence par le texte passe avant celui qui le contient.
    pantalon = (await client.get("/api/v1/suggestions", params={"q": "PANTAL"})).json()
    assert pantalon["produits"][0]["nom"].startswith("Pantalon")

    assert (await client.get("/api/v1/suggestions", params={"q": "b"})).status_code == 422
    vide = (await client.get("/api/v1/suggestions", params={"q": "zzzz"})).json()
    assert vide == {"produits": [], "rayons": [], "total": 0}


async def test_la_tunique_appelle_son_pantalon(client: AsyncClient) -> None:
    tunique = (await client.get("/api/v1/produits/tunique-col-v/complements")).json()
    # Même collection et rayon qui se porte avec : le pantalon Essentielle en premier.
    assert tunique[0]["slug"] == "pantalon-unisexe"


async def test_une_vente_du_marche_sort_du_stock(app: FastAPI, client: AsyncClient) -> None:
    app.state.parametres.cle_services = SecretStr("cle")
    await mouvement(client, "thermometre-digital", 5)
    thermometre = (await fiche(client, "thermometre-digital"))["id"]
    jamais_compte = (await fiche(client, "tensiometre-electronique"))["id"]

    async def dire(reference: str, attendu: int = 204, cle: str = "cle", **quantites: int) -> None:
        produits = {"thermometre": thermometre, "tensiometre": jamais_compte}
        articles = [{"produit_id": produits[p], "quantite": n} for p, n in quantites.items()]
        reponse = await client.put(
            f"/interne/v1/ventes-marche/{reference}",
            json={"articles": articles},
            headers={"X-Cle-Service": cle},
        )
        assert reponse.status_code == attendu, reponse.text

    await dire("MABCDEFG", 403, cle="autre", thermometre=3)
    for _ in range(2):  # redite, elle ne sort pas deux fois
        await dire("MABCDEFG", thermometre=3, tensiometre=1)
    assert stock(await fiche(client, "thermometre-digital")) == ("peu", 2)
    # Un article jamais compté ne devient pas « épuisé » parce qu'il s'en est vendu un.
    assert stock(await fiche(client, "tensiometre-electronique")) == (None, None)
    await dire("MHJKMNPQ", thermometre=2)
    assert stock(await fiche(client, "thermometre-digital"))[0] == "epuise"
    for _ in range(2):  # annulée : les pièces reviennent, une seule fois
        await dire("MABCDEFG")
    assert stock(await fiche(client, "thermometre-digital")) == ("peu", 3)
