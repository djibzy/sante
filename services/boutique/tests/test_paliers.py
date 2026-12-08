"""Papeterie professionnelle et prix dégressifs (paliers de quantité)."""

from typing import Any

from httpx import AsyncClient
from sqlalchemy import select

from boutique import paliers
from boutique.models import JournalAudit
from boutique.paliers import Palier

from .aides import fiche
from .conftest import jeton

ADMIN = jeton(["boutique:admin"], nom="Équipe Bibou")
CABINET = {
    "structure": "Clinique Pasteur",
    "prescripteur": "Dr Oumar Sangaré",
    "numero_ordre": "ML-77",
}


async def _ordonnanciers(client: AsyncClient, simples: int, dupliques: int) -> dict[str, Any]:
    produit = await fiche(client, "ordonnancier-a5")
    variantes = {v["sku"]: v["id"] for v in produit["variantes"]}
    lignes = [
        {
            "produit_id": produit["id"],
            "variante_id": variantes[sku],
            "quantite": n,
            "en_tete": CABINET,
        }
        for sku, n in (("ORDONNANCIER-A5-SIMPLE", simples), ("ORDONNANCIER-A5-DUPLI", dupliques))
        if n
    ]
    return {"lignes": lignes, "livraison": {"mode": "retrait"}}


def test_calcul_des_paliers() -> None:
    regles = [{"a_partir_de": 10, "remise_pourcent": 8}, {"a_partir_de": 50, "remise_pourcent": 15}]
    assert [paliers.remise(regles, q) for q in (1, 9, 10, 49, 50, 500)] == [0, 0, 8, 8, 15, 15]
    assert paliers.remise([], 1000) == 0
    assert paliers.appliquer(2_500, 8) == 2_300
    assert paliers.appliquer(2_500, 0) == 2_500
    assert paliers.appliquer(1_999, 15) == 1_699  # arrondi au franc le plus proche


def test_paliers_croissants() -> None:
    def verifier(*couples: tuple[int, int]) -> str | None:
        return paliers.verifier([Palier(a_partir_de=a, remise_pourcent=r) for a, r in couples])

    assert verifier((10, 5), (50, 10)) is None
    assert verifier() is None
    assert verifier((50, 5), (10, 10)) == "Les quantités des paliers doivent aller en croissant"
    assert "remise plus forte" in (verifier((10, 10), (50, 10)) or "")
    assert "Au plus 5" in (verifier(*((n * 10, n) for n in range(1, 7))) or "")


async def test_univers_papeterie(client: AsyncClient) -> None:
    rayons = (await client.get("/api/v1/rayons")).json()
    papeterie = {r["slug"] for r in rayons if r["univers"] == "papeterie"}
    assert papeterie == {"ordonnanciers", "registres", "carnets-a-souches", "papier-en-tete"}
    page = (await client.get("/api/v1/produits", params={"univers": "papeterie"})).json()
    assert page["total"] == 7
    ordonnancier = await fiche(client, "ordonnancier-a5")
    assert ordonnancier["fabrique_sur_commande"] is True  # imprimé à la demande
    assert ordonnancier["paliers"] == [
        {"a_partir_de": 10, "remise_pourcent": 8},
        {"a_partir_de": 50, "remise_pourcent": 15},
    ]
    assert [v["libelle"] for v in ordonnancier["variantes"]] == [
        "50 feuillets, simple",
        "50 feuillets, dupliqué autocopiant",
    ]


async def test_remise_selon_la_quantite_toutes_variantes_confondues(client: AsyncClient) -> None:
    neuf = await client.post("/api/v1/panier/chiffrage", json=await _ordonnanciers(client, 9, 0))
    ligne = neuf.json()["lignes"][0]
    assert (ligne["prix_unitaire"], ligne["remise_quantite"]) == (2_500, 0)

    # 6 simples et 4 dupliqués : dix ordonnanciers, le premier palier est atteint pour les deux.
    dix = await client.post("/api/v1/panier/chiffrage", json=await _ordonnanciers(client, 6, 4))
    chiffrage = dix.json()
    assert [(li["prix_unitaire"], li["remise_quantite"]) for li in chiffrage["lignes"]] == [
        (2_300, 8),
        (3_680, 8),
    ]
    assert chiffrage["sous_total"] == 6 * 2_300 + 4 * 3_680

    # Le prix professionnel est remisé lui aussi.
    pro = await client.post(
        "/api/v1/panier/chiffrage",
        json=await _ordonnanciers(client, 50, 0),
        headers=jeton(["boutique:pro"]),
    )
    assert pro.json()["lignes"][0]["prix_unitaire"] == 2_200 - 330


async def test_la_commande_garde_le_prix_remise(client: AsyncClient) -> None:
    corps = await _ordonnanciers(client, 10, 0)
    reponse = await client.post(
        "/api/v1/commandes",
        json={**corps, "client": {"nom": "Dr Oumar Sangaré", "telephone": "66 44 22 11"}},
    )
    assert reponse.status_code == 201, reponse.text
    commande = reponse.json()["commande"]
    assert commande["total"] == 10 * 2_300


async def test_devis_au_prix_du_palier(client: AsyncClient) -> None:
    corps = await _ordonnanciers(client, 20, 0)
    demande = await client.post(
        "/api/v1/devis",
        json={
            "etablissement": "Clinique Pasteur",
            "client": {"nom": "Dr Oumar Sangaré", "telephone": "66 44 22 11"},
            "lignes": corps["lignes"],
        },
    )
    assert demande.status_code == 201, demande.text
    reference = demande.json()["commande"]["reference"]
    await client.post(
        f"/api/v1/admin/commandes/{reference}/ordres-verifies",
        json={"numero_ordre": "ML-77", "source": "Tableau de l'Ordre"},
        headers=ADMIN,
    )
    emission = await client.put(
        f"/api/v1/admin/commandes/{reference}/devis", json=corps, headers=ADMIN
    )
    assert emission.status_code == 200, emission.text
    assert emission.json()["total"] == 20 * 2_300


async def test_la_gestion_regle_les_paliers(app: Any, client: AsyncClient) -> None:
    registre = await fiche(client, "registre-de-caisse")
    adresse = f"/api/v1/admin/produits/{registre['id']}"
    nouveaux = [{"a_partir_de": 3, "remise_pourcent": 4}, {"a_partir_de": 12, "remise_pourcent": 9}]
    reponse = await client.patch(adresse, json={"paliers": nouveaux}, headers=ADMIN)
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["paliers"] == nouveaux
    gestion = (await client.get(adresse, headers=ADMIN)).json()
    assert gestion["paliers"] == nouveaux

    desordre = list(reversed(nouveaux))
    refus = await client.patch(adresse, json={"paliers": desordre}, headers=ADMIN)
    assert refus.status_code == 422
    assert refus.json()["detail"] == "Les quantités des paliers doivent aller en croissant"
    trop = await client.patch(
        adresse, json={"paliers": [{"a_partir_de": 2, "remise_pourcent": 80}]}, headers=ADMIN
    )
    assert trop.status_code == 422

    sans = await client.patch(adresse, json={"paliers": []}, headers=ADMIN)
    assert sans.json()["paliers"] == []
    refus_client = await client.patch(adresse, json={"paliers": []}, headers=jeton())
    assert refus_client.status_code == 403

    async with app.state.sessions() as session:
        journal = await session.scalars(
            select(JournalAudit).where(JournalAudit.action == "produit.modifie")
        )
        assert any("paliers" in (j.details or {}).get("champs", []) for j in journal)
