import asyncio

from httpx import AsyncClient

from .aides import appeler, commande, produit, vendeur
from .conftest import jeton


async def test_un_panier_de_deux_boutiques(client: AsyncClient, voisins) -> None:
    a = await vendeur(client)
    b = await vendeur(client, nom="Marché Nature", type="nature", frais_livraison=700)
    pansements = await produit(client, a, stock=10)
    miel = await produit(client, b, nom="Miel local", categorie="naturel", prix=3500)
    lignes = [{"produit_id": pansements["id"], "quantite": 2},
              {"produit_id": miel["id"], "quantite": 1}]  # fmt: skip
    panier = await appeler(client, "POST", "/panier", {"lignes": lignes})
    assert (panier["produits"], panier["livraison"], panier["total"]) == (6500, 1200, 7700)
    assert panier["commandable"]
    retrait = await appeler(client, "POST", "/panier", {"lignes": lignes, "mode": "retrait"})
    assert retrait["total"] == 6500

    voisins.messages.clear()
    corps = commande(7700, (pansements, 2), (miel, 1))
    passee = await appeler(client, "POST", "/commandes", corps, None, 201)
    assert passee["total"] == 7700 and len(passee["parts"]) == 2
    assert {m[0] for m in voisins.messages} == {a.compte, b.compte}
    # Aucune coordonnée du client ne part par Telegram.
    assert not any("70" in m[1] or "Awa" in m[1] for m in voisins.messages)

    # Envoi répété sur un réseau lent : la même commande, le stock pris une seule fois.
    encore = await appeler(client, "POST", "/commandes", corps, None, 201)
    assert encore["reference"] == passee["reference"]
    page = await appeler(client, "GET", "/produits", params={"boutique": "pharmacie-du-fleuve"})
    assert page["elements"][0]["restant"] is None  # il en reste 8 : rien à signaler
    siens = await appeler(client, "GET", f"/vendeur/boutiques/{a.id}/produits", None, a.entetes)
    assert siens[0]["stock"] == 8

    # Chaque vendeur ne voit que sa part.
    chez_a = await appeler(client, "GET", f"/vendeur/boutiques/{a.id}/commandes", None, a.entetes)
    assert [x["nom"] for x in chez_a[0]["lignes"]] == ["Pansements"]
    assert chez_a[0]["telephone"] == "+22370112233"
    await appeler(client, "GET", f"/vendeur/boutiques/{a.id}/commandes", None, b.entetes, 404)
    prete = f"/vendeur/commandes/{chez_a[0]['id']}/statut"
    await appeler(client, "POST", prete, {"statut": "prete"}, b.entetes, 404)
    await appeler(client, "POST", prete, {"statut": "remise"}, a.entetes, 409)
    await appeler(client, "POST", prete, {"statut": "prete"}, a.entetes)
    await appeler(client, "POST", prete, {"statut": "remise"}, a.entetes)
    assert (
        await appeler(client, "GET", f"/vendeur/boutiques/{a.id}/commandes", None, a.entetes) == []
    )


async def test_le_suivi_demande_la_cle(client: AsyncClient) -> None:
    v = await vendeur(client)
    p = await produit(client, v, stock=3)
    corps = commande(3500, (p, 2))
    passee = await appeler(client, "POST", "/commandes", corps, None, 201)
    chemin = f"/commandes/{passee['reference']}"
    cle = {"X-Cle-Suivi": corps["cle"]}
    await appeler(client, "GET", chemin, attendu=404)
    await appeler(client, "GET", chemin, None, {"X-Cle-Suivi": "0" * 32}, 404)
    await appeler(client, "GET", chemin, None, jeton(), 404)
    suivi = await appeler(client, "GET", chemin, None, cle)
    assert suivi["parts"][0]["boutique"]["telephone"] == "+22376123456"

    annulation = f"{chemin}/parts/{suivi['parts'][0]['id']}/annulation"
    await appeler(client, "POST", annulation, None, None, 404)
    annulee = await appeler(client, "POST", annulation, None, cle)
    assert annulee["parts"][0]["statut"] == "annulee" and annulee["total"] == 0
    await appeler(client, "POST", annulation, None, cle, 409)
    siens = await appeler(client, "GET", f"/vendeur/boutiques/{v.id}/produits", None, v.entetes)
    assert siens[0]["stock"] == 3  # rendu, une seule fois


async def test_la_derniere_piece_ne_se_vend_qu_une_fois(client: AsyncClient) -> None:
    v = await vendeur(client)
    p = await produit(client, v, stock=1)
    reponses = await asyncio.gather(
        *(client.post("/api/v1/commandes", json=commande(2000, (p, 1))) for _ in range(5))
    )
    assert sorted(r.status_code for r in reponses) == [201, 409, 409, 409, 409]


async def test_ce_que_le_panier_refuse(client: AsyncClient) -> None:
    v = await vendeur(client, retrait=False)
    p = await produit(client, v, stock=2)
    # Le total vu n'est plus le bon : la personne relit avant de payer plus.
    await appeler(client, "POST", "/commandes", commande(1999, (p, 1)), None, 409)
    await appeler(client, "POST", "/commandes", commande(2000, (p, 1), adresse=""), None, 422)
    await appeler(client, "POST", "/commandes", commande(2000, (p, 1), telephone="12"), None, 422)
    # Le même produit en deux lignes ne contourne pas le stock.
    await appeler(client, "POST", "/commandes", commande(5000, (p, 2), (p, 1)), None, 409)
    panier = await appeler(
        client,
        "POST",
        "/panier",
        {"lignes": [{"produit_id": p["id"], "quantite": 3}], "mode": "retrait"},
    )
    assert "reste que 2" in panier["parts"][0]["lignes"][0]["probleme"]
    assert "livre seulement" in panier["parts"][0]["probleme"]
    assert not panier["commandable"]
    await appeler(client, "DELETE", f"/vendeur/produits/{p['id']}", None, v.entetes, 204)
    panier = await appeler(
        client, "POST", "/panier", {"lignes": [{"produit_id": p["id"], "quantite": 1}]}
    )
    assert panier["disparus"] == [p["id"]] and not panier["commandable"]


async def test_annulation_par_le_vendeur_avec_un_motif(client: AsyncClient, voisins) -> None:
    v = await vendeur(client)
    p = await produit(client, v)
    compte = "0193d2f0-0000-7000-8000-000000000001"
    client_connecte = jeton(compte=compte)
    corps = commande(2000, (p, 1))
    passee = await appeler(client, "POST", "/commandes", corps, client_connecte, 201)
    part = f"/vendeur/commandes/{passee['parts'][0]['id']}/statut"
    await appeler(client, "POST", part, {"statut": "annulee"}, v.entetes, 422)
    motif = {"statut": "annulee", "motif": "Plus en rayon"}
    await appeler(client, "POST", part, motif, v.entetes)
    assert voisins.messages[-1][0] == compte and "Plus en rayon" in voisins.messages[-1][1]
    miennes = await appeler(client, "GET", "/mes-commandes", None, client_connecte)
    assert miennes[0]["parts"][0]["motif"] == "Plus en rayon"


async def test_une_panne_du_bot_n_empeche_pas_de_commander(client: AsyncClient, voisins) -> None:
    v = await vendeur(client)
    p = await produit(client, v)
    voisins.en_panne = True
    await appeler(client, "POST", "/commandes", commande(2000, (p, 1)), None, 201)
