"""Broderie : deux lignes de 30 signes, fil et écriture choisis, jusqu'à l'atelier."""

from io import BytesIO
from typing import Any

from httpx import AsyncClient
from pypdf import PdfReader

from boutique import broderie

from .aides import avancer, commander, fiche, ligne
from .conftest import jeton

ADMIN = jeton(["boutique:admin"])
ATELIER = jeton(["boutique:atelier"])


async def chiffrer(client: AsyncClient, article: dict[str, Any]) -> Any:
    reponse = await client.post("/api/v1/panier/chiffrage", json={"lignes": [article]})
    assert reponse.status_code == 200, reponse.text
    return reponse.json()["lignes"][0]


def test_deux_lignes_de_trente_signes() -> None:
    assert broderie.lignes("Dr Traoré, Cardiologue") == ("Dr Traoré", "Cardiologue")
    assert not broderie.trop_long("A" * 30 + ", " + "B" * 30)
    assert broderie.trop_long("A" * 31)
    assert broderie.trop_long("Awa, " + "B" * 31)
    assert broderie.finition(None, None) is None
    assert broderie.finition("dore", "cursive") == "fil doré, écriture cursive"


async def test_le_panier_montre_l_article_et_refuse_un_texte_trop_long(client: AsyncClient) -> None:
    article = await ligne(client, "blouse-medicale-brodee", "M", personnalisation="Awa, Infirmière")
    chiffree = await chiffrer(client, {**article, "fil": "dore", "ecriture": "cursive"})
    assert (chiffree["fil"], chiffree["ecriture"]) == ("dore", "cursive")
    variante = next(
        v
        for v in (await fiche(client, "blouse-medicale-brodee"))["variantes"]
        if v["id"] == article["variante_id"]
    )
    assert (chiffree["couleur"], chiffree["couleur_hex"]) == (
        variante["couleur"],
        variante["couleur_hex"],
    )
    trop = await chiffrer(client, {**article, "personnalisation": "A" * 31})
    assert (trop["commandable"], trop["motif"]) == (False, broderie.TROP_LONG)
    # Sans texte, ni fil ni écriture : rien à broder.
    nue = await chiffrer(client, {**article, "personnalisation": " ", "fil": "dore"})
    assert (nue["personnalisation"], nue["fil"], nue["commandable"]) == (None, None, True)
    inconnu = await client.post(
        "/api/v1/panier/chiffrage", json={"lignes": [{**article, "fil": "arc-en-ciel"}]}
    )
    assert inconnu.status_code == 422


async def test_la_photo_suit_la_couleur(client: AsyncClient) -> None:
    produit = await fiche(client, "tunique-col-v")
    bordeaux = next(v for v in produit["variantes"] if v["couleur"] == "Bordeaux")
    autre = next(v for v in produit["variantes"] if v["couleur"] != "Bordeaux")
    photo = {"url": "/medias/produits/x.webp", "texte_alternatif": "Tunique", "couleur": "Bordeaux"}
    enregistree = await client.put(
        f"/api/v1/admin/produits/{produit['id']}/images", json={"images": [photo]}, headers=ADMIN
    )
    assert enregistree.status_code == 200, enregistree.text
    base = {"produit_id": produit["id"], "quantite": 1}
    assert (await chiffrer(client, {**base, "variante_id": bordeaux["id"]}))["image"] == photo[
        "url"
    ]
    # Jamais la photo d'une autre couleur.
    assert (await chiffrer(client, {**base, "variante_id": autre["id"]}))["image"] is None


async def test_le_fil_et_l_ecriture_vont_jusqu_a_l_atelier(client: AsyncClient) -> None:
    article = await ligne(client, "blouse-medicale-brodee", "M", personnalisation="Awa, Infirmière")
    creee = await commander(client, [{**article, "fil": "dore", "ecriture": "cursive"}])
    reference, cle = creee["commande"]["reference"], creee["cle_suivi"]
    [vue] = creee["commande"]["lignes"]
    assert (vue["fil"], vue["ecriture"]) == ("dore", "cursive")
    assert "cout_unitaire" not in vue  # le coût ne sort jamais
    await avancer(client, reference, ADMIN, "confirmee")
    [ordre] = (await client.get("/api/v1/atelier/ordres", headers=ATELIER)).json()
    assert ordre["finition"] == "fil doré, écriture cursive"
    etiquettes = await client.get("/api/v1/atelier/etiquettes.pdf", headers=ATELIER)
    assert "fil doré, écriture cursive" in PdfReader(BytesIO(etiquettes.content)).pages[
        0
    ].extract_text().replace("\n", " ")
    repris = await client.get(f"/api/v1/suivi/{reference}/a-recommander", params={"cle": cle})
    assert repris.json()["lignes"][0]["fil"] == "dore"


async def test_poste_de_couture(client: AsyncClient) -> None:
    postes = (await client.get("/api/v1/atelier/postes", headers=ATELIER)).json()
    couture = next(p for p in postes if p["code"] == "couture")
    assert (couture["nom"], couture["capacite_jour"]) == ("Couture", 10)
    produit = await fiche(client, "tunique-col-v")
    change = await client.patch(
        f"/api/v1/admin/produits/{produit['id']}", json={"poste_atelier": "couture"}, headers=ADMIN
    )
    assert change.status_code == 200, change.text
    creee = await commander(client, [await ligne(client, "tunique-col-v", "M")])
    await avancer(client, creee["commande"]["reference"], ADMIN, "confirmee")
    [ordre] = (await client.get("/api/v1/atelier/ordres", headers=ATELIER)).json()
    assert ordre["poste"] == "couture"
