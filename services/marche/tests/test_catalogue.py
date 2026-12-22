from httpx import AsyncClient

from .aides import EQUIPE, appeler, produit, vendeur


async def test_une_boutique_ne_vend_qu_une_fois_acceptee(client: AsyncClient) -> None:
    v = await vendeur(client, ouverte=False)
    p = await produit(client, v)
    assert (await appeler(client, "GET", "/produits"))["total"] == 0
    await appeler(client, "GET", f"/produits/{p['id']}", attendu=404)
    await appeler(client, "GET", "/boutiques/pharmacie-du-fleuve", attendu=404)
    decision = {"statut": "ouverte", "est_verifiee": True}
    await appeler(client, "POST", f"/equipe/boutiques/{v.id}/decision", decision, EQUIPE)
    page = await appeler(client, "GET", "/produits")
    assert page["elements"][0]["boutique"]["est_verifiee"] is True
    # Le numéro de la boutique n'est donné qu'à qui a commandé.
    assert "telephone" not in page["elements"][0]["boutique"]
    assert (await appeler(client, "GET", "/categories"))[0] == {
        "slug": "premiers-soins", "nom": "Premiers soins", "nombre": 1, "photo": p["photo"]
    }  # fmt: skip


async def test_recherche_sans_accents_et_dans_les_noms_de_boutique(client: AsyncClient) -> None:
    v = await vendeur(client)
    await produit(client, v, nom="Pèse-bébé", categorie="bebe", prix=9000)
    await produit(client, v, nom="Savon 100 %", categorie="hygiene", prix=700)

    async def noms(**filtres: str) -> list[str]:
        page = await appeler(client, "GET", "/produits", params=filtres)
        return [p["nom"] for p in page["elements"]]

    assert await noms(q="bebe pese") == ["Pèse-bébé"]
    assert await noms(q="100 %") == ["Savon 100 %"]
    assert await noms(q="fleuve", tri="prix_croissant") == ["Savon 100 %", "Pèse-bébé"]
    assert await noms(categorie="hygiene") == ["Savon 100 %"]
    assert await noms(boutique="autre") == []


async def test_aussi_vendu_par_les_autres_boutiques(client: AsyncClient) -> None:
    a, b = await vendeur(client), await vendeur(client, nom="Médical Plus", type="materiel")
    chez_a = await produit(client, a, nom="Pèse-personne", categorie="mesure", prix=14000)
    chez_b = await produit(client, b, nom="Pèse personne", categorie="mesure", prix=12500)
    await produit(client, b, nom="Balance de cuisine", categorie="mesure", prix=8500)
    fiche = await appeler(client, "GET", f"/produits/{chez_a['id']}")
    assert [p["id"] for p in fiche["ailleurs"]] == [chez_b["id"]]


async def test_pause_masque_et_retrait_par_l_equipe(client: AsyncClient, voisins) -> None:
    v = await vendeur(client)
    p = await produit(client, v)
    total = "/produits"
    retrait = f"/equipe/produits/{p['id']}/retrait"
    await appeler(client, "POST", retrait, {"motif": "Photo trompeuse"}, EQUIPE)
    assert (await appeler(client, "GET", total))["total"] == 0
    assert voisins.messages[-1][0] == v.compte and "Photo trompeuse" in voisins.messages[-1][1]
    # Le vendeur ne peut ni le remettre, ni effacer la trace.
    corps = {"nom": "Pansements", "categorie": "premiers-soins", "prix": 1500}
    await appeler(client, "PUT", f"/vendeur/produits/{p['id']}", corps, v.entetes)
    assert (await appeler(client, "GET", total))["total"] == 0
    await appeler(client, "DELETE", f"/vendeur/produits/{p['id']}", None, v.entetes, 409)
    await appeler(client, "POST", retrait, {"motif": ""}, EQUIPE)
    assert (await appeler(client, "GET", total))["total"] == 1

    fiche = {**v.boutique, "telephone": "76123456", "en_pause": True}
    await appeler(client, "PUT", f"/vendeur/boutiques/{v.id}", fiche, v.entetes)
    assert (await appeler(client, "GET", total))["total"] == 0
    assert await appeler(client, "GET", "/boutiques") == []
