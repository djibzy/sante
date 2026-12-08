"""Mode aperçu : le propriétaire voit le catalogue d'essai, le public jamais ; un produit
d'essai se chiffre dans le panier du propriétaire mais ne se commande jamais."""

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import func, select

from boutique.catalogue_essai import PRODUITS, fcfa
from boutique.donnees_demo import variantes
from boutique.models import Commande, JournalAudit, OrdreFabrication

from .aides import ADRESSE, zone
from .conftest import jeton
from .test_equipe import GERANT

ESSAI = "/api/v1/admin/essai"
SLUG = next(d["slug"] for d in PRODUITS if d["nom"] == "Blouse femme Awa · Djoliba")
APERCU = {"apercu": "1"}


async def _charger(client: AsyncClient) -> dict[str, object]:
    reponse = await client.post(ESSAI, headers=GERANT)
    assert reponse.status_code == 200, reponse.text
    return dict(reponse.json())


async def _slugs(client: AsyncClient, headers: dict[str, str]) -> set[str]:
    params = {"par_page": "60", **APERCU}
    reponse = await client.get("/api/v1/produits", params=params, headers=headers)
    assert reponse.status_code == 200, reponse.text
    return {p["slug"] for p in reponse.json()["elements"]}


async def test_prix_d_essai_convertis_en_fcfa() -> None:
    assert fcfa(49.90) == 32_500
    assert fcfa(66.50) == 43_500
    assert all(d["slug"].startswith("essai-") for d in PRODUITS)
    assert len({d["slug"] for d in PRODUITS}) == len(PRODUITS)
    assert max(len(v.sku) for d in PRODUITS for v in variantes(d)) <= 60
    assert not any("Belissa" in str(d) or "Pulse" in str(d) for d in PRODUITS)


async def test_seul_le_proprietaire_voit_le_catalogue_d_essai(
    app: FastAPI, client: AsyncClient
) -> None:
    charge = await _charger(client)
    assert charge["nombre_produits"] == len(PRODUITS) and charge["rayons_absents"] == []
    assert (await _charger(client))["nombre_produits"] == len(PRODUITS)  # pas de doublon

    # Le public, un client connecté ou un membre de l'équipe : rien ne change, même avec
    # ?apercu=1.
    for entetes in ({}, jeton(), jeton(["boutique:pro"])):
        assert not any(s.startswith("essai-") for s in await _slugs(client, headers=entetes))
        fiche = await client.get(f"/api/v1/produits/{SLUG}", params=APERCU, headers=entetes)
        assert fiche.status_code == 404
    assert (await client.get(f"/api/v1/produits/{SLUG}", headers=GERANT)).status_code == 404

    # Le propriétaire, en mode aperçu : les produits d'essai en plus des produits réels.
    slugs = await _slugs(client, headers=GERANT)
    assert SLUG in slugs and "blouse-medicale-brodee" in slugs
    fiche = await client.get(f"/api/v1/produits/{SLUG}", params=APERCU, headers=GERANT)
    assert fiche.status_code == 200
    assert fiche.headers["cache-control"] == "private, no-store"
    detail = fiche.json()
    assert detail["est_essai"] is True and detail["collection"] == "Djoliba"
    assert detail["prix_public"] == 32_500
    avis = await client.get(f"/api/v1/produits/{SLUG}/avis", params=APERCU, headers=GERANT)
    assert avis.status_code == 200 and avis.json()["nombre"] == 0
    assert (await client.get(f"/api/v1/produits/{SLUG}/avis", params=APERCU)).status_code == 404
    rayons = await client.get("/api/v1/rayons", params=APERCU, headers=GERANT)
    public = await client.get("/api/v1/rayons")
    nombres = [
        {r["slug"]: r["nombre_produits"] for r in reponse.json()}["blouses-medicales"]
        for reponse in (rayons, public)
    ]
    assert nombres[0] > nombres[1]


async def test_un_produit_d_essai_ne_se_commande_jamais(app: FastAPI, client: AsyncClient) -> None:
    await _charger(client)
    fiche = (await client.get(f"/api/v1/produits/{SLUG}", params=APERCU, headers=GERANT)).json()
    variante = fiche["variantes"][0]
    lignes = [{"produit_id": fiche["id"], "variante_id": variante["id"], "quantite": 2}]
    livraison = {"mode": "livraison", "zone_id": await zone(client), "adresse": ADRESSE}

    # Panier du propriétaire en aperçu : chiffré pour l'essai, marqué « essai ».
    chiffrage = await client.post(
        "/api/v1/panier/chiffrage",
        params=APERCU,
        json={"lignes": lignes, "livraison": livraison},
        headers=GERANT,
    )
    assert chiffrage.status_code == 200, chiffrage.text
    assert chiffrage.json()["essai"] is True
    assert chiffrage.json()["sous_total"] == 65_000

    # Hors aperçu, ou pour un autre visiteur : la ligne n'est pas commandable.
    for params, entetes in (({}, GERANT), (APERCU, {})):
        autre = await client.post(
            "/api/v1/panier/chiffrage",
            params=params,
            json={"lignes": lignes, "livraison": livraison},
            headers=entetes,
        )
        assert autre.json()["commandable"] is False and autre.json()["sous_total"] == 0
        assert "produit d'essai" in autre.json()["lignes"][0]["motif"]

    # La commande et la demande de devis sont refusées, même au propriétaire en aperçu.
    client_ = {"nom": "Djibril Essai", "telephone": "76 12 34 56"}
    for adresse, corps in (
        ("/api/v1/commandes", {"client": client_, "livraison": livraison, "lignes": lignes}),
        (
            "/api/v1/devis",
            {
                "client": client_,
                "livraison": livraison,
                "lignes": lignes,
                "etablissement": "CSCOM d'essai",
            },
        ),
    ):
        refus = await client.post(adresse, params=APERCU, json=corps, headers=GERANT)
        assert refus.status_code == 422, refus.text
        assert "produit d'essai" in refus.json()["detail"]
    async with app.state.sessions() as session:
        assert await session.scalar(select(func.count(Commande.id))) == 0
        assert await session.scalar(select(func.count(OrdreFabrication.id))) == 0


async def test_un_produit_d_essai_ne_devient_jamais_public(client: AsyncClient) -> None:
    await _charger(client)
    fiche = (await client.get(f"/api/v1/produits/{SLUG}", params=APERCU, headers=GERANT)).json()
    refus = await client.patch(
        f"/api/v1/admin/produits/{fiche['id']}", json={"est_actif": True}, headers=GERANT
    )
    assert refus.status_code == 422 and "essai" in refus.json()["detail"]
    assert (await client.get(f"/api/v1/produits/{SLUG}")).status_code == 404


async def test_le_proprietaire_efface_le_catalogue_d_essai(
    app: FastAPI, client: AsyncClient
) -> None:
    # Personne d'autre ne charge ni n'efface le catalogue d'essai.
    for methode in ("GET", "POST", "DELETE"):
        assert (await client.request(methode, ESSAI)).status_code == 401
        assert (await client.request(methode, ESSAI, headers=jeton())).status_code == 403

    await _charger(client)
    efface = await client.delete(ESSAI, headers=GERANT)
    assert efface.status_code == 200 and efface.json()["nombre_produits"] == 0
    assert (await client.get(ESSAI, headers=GERANT)).json()["nombre_produits"] == 0
    assert not any(s.startswith("essai-") for s in await _slugs(client, headers=GERANT))
    assert "blouse-medicale-brodee" in await _slugs(client, headers=GERANT)  # le reste demeure
    async with app.state.sessions() as session:
        actions = list(await session.scalars(select(JournalAudit.action)))
    assert actions.count("essai.charge") == 1 and actions.count("essai.efface") == 1
