"""Livraison offerte et délai d'échange, réglés par le propriétaire dans la gestion."""

from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from boutique.models import JournalAudit

from .aides import ADRESSE, commander, ligne, zone
from .conftest import jeton
from .test_equipe import GERANT

VENTE = "/api/v1/admin/reglages/vente"


async def chiffrer(client: AsyncClient, quantite: int, mode: str = "livraison") -> dict[str, Any]:
    livraison: dict[str, Any] = {"mode": mode}
    if mode == "livraison":
        livraison |= {"zone_id": await zone(client), "adresse": ADRESSE}
    corps = {
        "lignes": [await ligne(client, "kit-hygiene", quantite=quantite)],
        "livraison": livraison,
    }
    reponse = await client.post("/api/v1/panier/chiffrage", json=corps)
    assert reponse.status_code == 200, reponse.text
    donnees: dict[str, Any] = reponse.json()
    return donnees


async def test_par_defaut_rien_n_est_promis(client: AsyncClient) -> None:
    reglages = (await client.get("/api/v1/reglages")).json()
    assert (reglages["livraison_offerte_des"], reglages["echange_jours"]) == (None, None)
    chiffrage = await chiffrer(client, 5)
    assert chiffrage["frais_livraison"] == 1_000
    assert (chiffrage["livraison_offerte_des"], chiffrage["manque_livraison_offerte"]) == (
        None,
        None,
    )
    assert chiffrage["livraison_offerte"] is False


async def test_livraison_offerte_a_partir_du_seuil(app: FastAPI, client: AsyncClient) -> None:
    regle = await client.put(
        VENTE, json={"livraison_offerte_des": 10_000, "echange_jours": 7}, headers=GERANT
    )
    assert regle.status_code == 200, regle.text
    assert (regle.json()["livraison_offerte_des"], regle.json()["echange_jours"]) == (10_000, 7)

    # Un kit (7 500 FCFA) : il manque 2 500 FCFA, les frais restent.
    un = await chiffrer(client, 1)
    assert (un["frais_livraison"], un["manque_livraison_offerte"]) == (1_000, 2_500)
    assert un["livraison_offerte"] is False and un["total"] == 8_500

    # Deux kits (15 000 FCFA) : livraison offerte.
    deux = await chiffrer(client, 2)
    assert (deux["frais_livraison"], deux["manque_livraison_offerte"]) == (0, 0)
    assert deux["livraison_offerte"] is True and deux["total"] == 15_000

    # Retrait à la boutique : toujours gratuit, rien d'« offert ».
    retrait = await chiffrer(client, 2, "retrait")
    assert (retrait["frais_livraison"], retrait["livraison_offerte"]) == (0, False)

    # La commande reprend la même règle.
    livraison = {"mode": "livraison", "zone_id": await zone(client), "adresse": ADRESSE}
    creee = await commander(
        client, [await ligne(client, "kit-hygiene", quantite=2)], livraison=livraison
    )
    assert (creee["commande"]["frais_livraison"], creee["commande"]["total"]) == (0, 15_000)

    # Revenir en arrière : plus de livraison offerte, échanges « à voir ensemble ».
    vide = await client.put(VENTE, json={}, headers=GERANT)
    assert (vide.json()["livraison_offerte_des"], vide.json()["echange_jours"]) == (None, None)
    assert (await chiffrer(client, 2))["frais_livraison"] == 1_000
    async with app.state.sessions() as session:
        actions = list(await session.scalars(select(JournalAudit.action)))
    assert actions.count("reglages.vente") == 2


async def test_valeurs_refusees_et_droits(client: AsyncClient) -> None:
    for corps in ({"livraison_offerte_des": 0}, {"echange_jours": -1}, {"echange_jours": 91}):
        assert (await client.put(VENTE, json=corps, headers=GERANT)).status_code == 422
    sans_echange = await client.put(VENTE, json={"echange_jours": 0}, headers=GERANT)
    assert sans_echange.json()["echange_jours"] == 0
    refus = await client.put(VENTE, json={"echange_jours": 7}, headers=jeton())
    assert refus.status_code == 403
