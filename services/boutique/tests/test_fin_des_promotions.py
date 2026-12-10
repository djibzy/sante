"""Date de fin d'une promotion : montrée sur la fiche, puis le prix normal revient seul."""

from datetime import timedelta

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from boutique.models import JournalAudit
from boutique.promotions import fin as promotions

from .aides import fiche
from .conftest import jeton

ADMIN = jeton(["boutique:admin"])


async def test_la_promotion_s_arrete_le_lendemain_du_dernier_jour(
    app: FastAPI, client: AsyncClient
) -> None:
    pantalon = await fiche(client, "pantalon-unisexe")
    adresse = f"/api/v1/admin/produits/{pantalon['id']}"
    prix = pantalon["prix_public"]
    dernier_jour = promotions.aujourd_hui() + timedelta(days=2)

    # Pas de date sans prix barré, ni de date passée.
    sans_prix_barre = {"promo_jusqu_au": str(dernier_jour)}
    assert (await client.patch(adresse, json=sans_prix_barre, headers=ADMIN)).status_code == 422
    hier = {"prix_avant_promo": prix + 1_000, "promo_jusqu_au": str(dernier_jour - timedelta(3))}
    assert (await client.patch(adresse, json=hier, headers=ADMIN)).status_code == 422

    promo = {
        "prix_public": prix - 500,
        "prix_avant_promo": prix,
        "promo_jusqu_au": str(dernier_jour),
    }
    assert (await client.patch(adresse, json=promo, headers=ADMIN)).status_code == 200
    vue = await fiche(client, "pantalon-unisexe")
    assert (vue["prix_public"], vue["prix_avant_promo"], vue["promo_jusqu_au"]) == (
        prix - 500,
        prix,
        str(dernier_jour),
    )

    # Le dernier jour, rien ne change ; le lendemain, le prix normal revient.
    async with app.state.sessions() as session:
        assert await promotions.terminer_dans(session, dernier_jour) == 0
    await promotions.terminer(app.state.sessions, dernier_jour + timedelta(days=1))
    apres = await fiche(client, "pantalon-unisexe")
    assert (apres["prix_public"], apres["prix_avant_promo"], apres["promo_jusqu_au"]) == (
        prix,
        None,
        None,
    )
    async with app.state.sessions() as session:
        actions = list(await session.scalars(select(JournalAudit.action)))
    assert actions.count("produit.promo_terminee") == 1


async def test_retirer_le_prix_barre_retire_la_date(client: AsyncClient) -> None:
    pantalon = await fiche(client, "pantalon-unisexe")
    adresse = f"/api/v1/admin/produits/{pantalon['id']}"
    dernier_jour = str(promotions.aujourd_hui())
    promo = {"prix_avant_promo": pantalon["prix_public"] + 1_000, "promo_jusqu_au": dernier_jour}
    assert (await client.patch(adresse, json=promo, headers=ADMIN)).status_code == 200
    assert (await fiche(client, "pantalon-unisexe"))["promo_jusqu_au"] == dernier_jour
    fin = await client.patch(adresse, json={"prix_avant_promo": None}, headers=ADMIN)
    assert fin.status_code == 200, fin.text
    assert (await fiche(client, "pantalon-unisexe"))["promo_jusqu_au"] is None
