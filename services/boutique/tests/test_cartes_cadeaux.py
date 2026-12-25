"""Cartes cadeaux : vendues, dépensées en plusieurs fois, rendues sur la carte."""

import asyncio
from datetime import UTC, datetime
from typing import Any

from httpx import AsyncClient

from .aides import avancer, ligne
from .conftest import jeton

ADMIN = jeton(["boutique:admin"])
AUJOURD_HUI = str(datetime.now(UTC).date())


async def vendre(client: AsyncClient, montant: int = 10_000, **autres: Any) -> Any:
    reponse = await client.post(
        "/api/v1/admin/cartes-cadeaux",
        json={"montant": montant, "acheteur": "Moussa Keïta", "moyen": "especes", **autres},
        headers=ADMIN,
    )
    assert reponse.status_code == 201, reponse.text
    return reponse.json()


async def acheter(client: AsyncClient, code: str, telephone: str = "76 12 34 56") -> Any:
    return await client.post(
        "/api/v1/commandes",
        json={
            "client": {"nom": "Awa Sidibé", "telephone": telephone},
            "livraison": {"mode": "retrait"},
            "lignes": [await ligne(client, "kit-hygiene")],  # 7 500 FCFA
            "carte_cadeau": code,
        },
    )


async def solde(client: AsyncClient, code: str) -> Any:
    reponse = await client.post("/api/v1/cartes-cadeaux/solde", json={"code": code})
    return reponse.json()["solde"] if reponse.status_code == 200 else reponse.json()["detail"]


async def test_la_carte_paie_puis_garde_le_reste(client: AsyncClient) -> None:
    carte = await vendre(client)
    code = carte["code"]
    assert await solde(client, f" {code.lower()} ") == 10_000
    corps = {"lignes": [await ligne(client, "kit-hygiene")], "carte_cadeau": code}
    chiffrage = (await client.post("/api/v1/panier/chiffrage", json=corps)).json()
    assert (chiffrage["carte_cadeau"], chiffrage["carte_solde_apres"]) == (7_500, 2_500)
    faux = (
        await client.post("/api/v1/panier/chiffrage", json={**corps, "carte_cadeau": "BIBOU-X"})
    ).json()
    assert faux["carte_cadeau"] == 0 and "n'existe pas" in faux["carte_refusee"]

    premiere = (await acheter(client, code)).json()["commande"]
    assert (premiere["montant_paye"], premiere["reste_a_payer"]) == (7_500, 0)
    seconde = (await acheter(client, code)).json()["commande"]
    assert (seconde["montant_paye"], seconde["reste_a_payer"]) == (2_500, 5_000)
    assert "entièrement dépensée" in await solde(client, code)
    refus = await acheter(client, code)
    assert refus.status_code == 422

    # La seconde est annulée avant d'être confirmée : l'argent revient sur la carte.
    annulee = await avancer(client, seconde["reference"], ADMIN, "annulee")
    assert (annulee["montant_paye"], annulee["du_au_client"]) == (0, 0)
    assert await solde(client, code) == 2_500


async def test_un_seul_encaissement_a_la_vente(client: AsyncClient) -> None:
    code = (await vendre(client))["code"]
    await acheter(client, code)
    periode = {"du": AUJOURD_HUI, "au": AUJOURD_HUI}
    tableau = await client.get("/api/v1/admin/tableau-de-bord", params=periode, headers=ADMIN)
    ventes = tableau.json()["ventes"]
    assert (ventes["encaisse"], ventes["encaisse_en_ligne"]) == (10_000, 0)
    assert (ventes["cartes_vendues"], ventes["paye_par_carte"]) == (10_000, 7_500)
    export = await client.get(
        "/api/v1/admin/exports/encaissements.csv", params=periode, headers=ADMIN
    )
    lignes = export.text.strip().splitlines()
    assert len(lignes) == 2 and "Carte cadeau vendue" in lignes[1]


async def test_la_part_de_la_carte_ne_se_rend_pas_en_especes(client: AsyncClient) -> None:
    code = (await vendre(client, 5_000))["code"]
    reference = (await acheter(client, code)).json()["commande"]["reference"]
    chemin = f"/api/v1/admin/commandes/{reference}"
    await avancer(client, reference, ADMIN, "confirmee")
    await client.post(
        f"{chemin}/paiements", json={"montant": 2_500, "moyen": "especes"}, headers=ADMIN
    )
    # Correction des articles : il reste 5 500 FCFA de trop-perçu.
    livre = {"lignes": [{"libelle": "Retouche", "quantite": 1, "prix_unitaire": 2_000}]}
    corrigee = await client.put(f"{chemin}/articles", json=livre, headers=ADMIN)
    assert corrigee.status_code == 409  # confirmée : on annule
    await avancer(client, reference, ADMIN, "annulee")
    vue = (await client.get(chemin, headers=ADMIN)).json()
    assert (vue["du_au_client"], vue["montant_paye"]) == (2_500, 2_500)
    assert await solde(client, code) == 5_000
    refus = await client.post(
        f"{chemin}/remboursements", json={"montant": 2_500, "moyen": "carte_cadeau"}, headers=ADMIN
    )
    assert refus.status_code == 409
    rendu = await client.post(
        f"{chemin}/remboursements", json={"montant": 2_500, "moyen": "especes"}, headers=ADMIN
    )
    assert rendu.status_code == 201 and rendu.json()["du_au_client"] == 0


async def test_trop_percu_paye_par_carte(client: AsyncClient) -> None:
    code = (await vendre(client))["code"]
    reference = (await acheter(client, code)).json()["commande"]["reference"]
    chemin = f"/api/v1/admin/commandes/{reference}"
    livre = {"lignes": [{"libelle": "Retouche", "quantite": 1, "prix_unitaire": 2_000}]}
    corrigee = await client.put(f"{chemin}/articles", json=livre, headers=ADMIN)
    assert corrigee.json()["du_au_client"] == 5_500
    especes = await client.post(
        f"{chemin}/remboursements", json={"montant": 5_500, "moyen": "especes"}, headers=ADMIN
    )
    assert especes.status_code == 422 and "sur la carte" in especes.json()["detail"]
    sur_carte = await client.post(
        f"{chemin}/remboursements", json={"montant": 5_500, "moyen": "carte_cadeau"}, headers=ADMIN
    )
    assert sur_carte.status_code == 201 and sur_carte.json()["du_au_client"] == 0
    assert await solde(client, code) == 8_000


async def test_a_la_boutique_et_carte_bloquee(client: AsyncClient) -> None:
    carte = await vendre(client, 5_000)
    creee = await client.post(
        "/api/v1/commandes",
        json={
            "client": {"nom": "Awa", "telephone": "76 12 34 56"},
            "livraison": {"mode": "retrait"},
            "lignes": [await ligne(client, "kit-hygiene")],
        },
    )
    chemin = f"/api/v1/admin/commandes/{creee.json()['commande']['reference']}"
    manuel = await client.post(
        f"{chemin}/paiements", json={"montant": 100, "moyen": "carte_cadeau"}, headers=ADMIN
    )
    assert manuel.status_code == 422  # une carte s'encaisse avec son code
    await client.patch(
        f"/api/v1/admin/cartes-cadeaux/{carte['id']}", json={"est_active": False}, headers=ADMIN
    )
    bloquee = await client.post(
        f"{chemin}/carte-cadeau", json={"code": carte["code"]}, headers=ADMIN
    )
    assert bloquee.status_code == 422
    await client.patch(
        f"/api/v1/admin/cartes-cadeaux/{carte['id']}", json={"est_active": True}, headers=ADMIN
    )
    payee = await client.post(f"{chemin}/carte-cadeau", json={"code": carte["code"]}, headers=ADMIN)
    assert payee.status_code == 200 and payee.json()["reste_a_payer"] == 2_500
    anonyme = await client.get("/api/v1/admin/cartes-cadeaux", headers=jeton())
    assert anonyme.status_code == 403


async def test_deux_commandes_simultanees_ne_depensent_pas_deux_fois(client: AsyncClient) -> None:
    code = (await vendre(client))["code"]
    reponses = await asyncio.gather(*(acheter(client, code, f"76 00 00 0{i}") for i in range(3)))
    payes = [r.json()["commande"]["montant_paye"] for r in reponses if r.status_code == 201]
    assert sum(payes) == 10_000
