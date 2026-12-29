"""La simulation : tout s'essaie jusqu'au bout, rien ne touche aux vraies données."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import jwt
import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import func, select

from marche.models import Boutique, Commande, JournalAudit, Produit, StatutCommande
from marche.simulation import EXEMPLES
from socle.personnages import PERSONNAGES, personnage
from socle.simulation import AUDIENCE, reglages_neutres, revendications

from .aides import EQUIPE, appeler, commande, produit, vendeur
from .conftest import CLE, Voisins, jeton


def comme(cle: str, outil: str = "marche", **autres: Any) -> dict[str, str]:
    """Le jeton que Comptes donne pour ce personnage."""
    p = personnage(outil, cle)
    assert p is not None
    contenu = revendications(p, emetteur="comptes", duree=timedelta(minutes=15)) | autres
    return {"Authorization": f"Bearer {jwt.encode(contenu, CLE, algorithm='EdDSA')}"}


async def compter(app: FastAPI) -> list[int]:
    async with app.state.sessions() as session:
        return [
            await session.scalar(select(func.count()).select_from(m)) or 0
            for m in (Boutique, Produit, Commande, JournalAudit)
        ]


async def test_acheter_puis_preparer_sans_effet_reel(
    app: FastAPI, client: AsyncClient, voisins: Voisins
) -> None:
    tenu = await vendeur(client)
    await produit(client, tenu, nom="Vrai produit")
    voisins.messages.clear()
    voisins.equipe.clear()
    avant = await compter(app)

    vus = await appeler(client, "GET", "/produits", entetes=comme("acheteur"))
    noms = {p["nom"] for p in vus["elements"]}
    assert "Pansements assortis" in noms and "Vrai produit" not in noms
    choisi = next(p for p in vus["elements"] if p["nom"] == "Savon doux")

    passee = await appeler(
        client, "POST", "/commandes", commande(2 * 750 + 500, (choisi, 2)), comme("acheteur"), 201
    )
    siennes = await appeler(client, "GET", "/mes-commandes", entetes=comme("acheteur"))
    assert passee["reference"] in {c["reference"] for c in siennes}

    # Le vendeur de la simulation la reçoit et la prépare.
    async with app.state.simulation.app().state.sessions() as session:
        faite = await session.scalar(
            select(Commande).where(Commande.reference == passee["reference"])
        )
        assert faite is not None
    part = passee["parts"][0]["id"]
    await appeler(
        client,
        "POST",
        f"/vendeur/commandes/{part}/statut",
        {"statut": StatutCommande.PRETE},
        comme("vendeur"),
    )

    # Rien n'a bougé dans le vrai marché, et aucun message n'est parti.
    assert await compter(app) == avant
    assert not voisins.messages and not voisins.equipe and not voisins.sms
    assert await appeler(client, "GET", "/mes-commandes", entetes=jeton()) == []
    vrais = await appeler(client, "GET", "/produits")
    assert {p["nom"] for p in vrais["elements"]} == {"Vrai produit"}


async def test_recommencer_remet_les_exemples(app: FastAPI, client: AsyncClient) -> None:
    await produit(client, await vendeur(client))
    avant = await compter(app)
    qui = comme("acheteur")
    await appeler(client, "POST", "/simulation/recommencer", entetes=qui, attendu=204)
    assert len(await appeler(client, "GET", "/mes-commandes", entetes=qui)) == 4
    vus = await appeler(client, "GET", "/produits", entetes=qui)
    savon = next(p for p in vus["elements"] if p["nom"] == "Savon doux")
    await appeler(client, "POST", "/commandes", commande(1250, (savon, 1)), qui, 201)
    assert len(await appeler(client, "GET", "/mes-commandes", entetes=qui)) == 5
    await appeler(client, "POST", "/simulation/recommencer", entetes=qui, attendu=204)
    assert len(await appeler(client, "GET", "/mes-commandes", entetes=qui)) == 4
    assert await compter(app) == avant


async def test_un_jeton_de_simulation_n_ouvre_rien_de_vrai(
    app: FastAPI, client: AsyncClient
) -> None:
    """Même le personnage de l'équipe : il n'est de l'équipe que dans la simulation."""
    tenu = await vendeur(client, ouverte=False)
    dedans = await client.get("/api/v1/equipe/boutiques", headers=comme("equipe"))
    assert dedans.status_code == 200, dedans.text
    assert dedans.headers["x-simulation"] == "1"
    assert tenu.id not in dedans.text
    # Hors de l'aiguillage, la vraie vérification le refuse.
    refuse = comme("equipe")["Authorization"].removeprefix("Bearer ")
    with pytest.raises(Exception, match="Audience"):
        app.state.verificateur.verifier(refuse)


async def test_jetons_refuses(client: AsyncClient) -> None:
    passe = datetime.now(UTC) - timedelta(hours=1)
    for entetes, attendu in (
        (comme("acheteur", exp=passe), 401),
        (comme("etudiant", outil="formation"), 403),
        ({"Authorization": comme("acheteur")["Authorization"][:-6] + "AAAAAA"}, 401),
    ):
        reponse = await client.get("/api/v1/produits", headers=entetes)
        assert reponse.status_code == attendu, reponse.text
    # Sans jeton de simulation, ni « recommencer », ni en-tête.
    assert (await client.post("/api/v1/simulation/recommencer", headers=EQUIPE)).status_code == 404
    assert "x-simulation" not in (await client.get("/api/v1/produits")).headers


async def test_un_visiteur_n_a_pas_de_compte(client: AsyncClient) -> None:
    vus = await client.get("/api/v1/produits", headers=comme("visiteur"))
    assert vus.status_code == 200 and vus.json()["elements"]
    assert (await client.get("/api/v1/mes-commandes", headers=comme("visiteur"))).status_code == 401


def test_aucun_reglage_ne_mene_dehors(app: FastAPI) -> None:
    neutres = reglages_neutres(app.state.parametres, EXEMPLES)
    assert neutres.url_comptes == neutres.url_bibou == ""
    assert neutres.cle_services.get_secret_value() == ""
    assert neutres.db_schema == "simulation" and neutres.jwt_audience == AUDIENCE
    assert Path(neutres.dossier_medias).name == "simulation"
    assert len({p.id for p in PERSONNAGES}) == len(PERSONNAGES)
