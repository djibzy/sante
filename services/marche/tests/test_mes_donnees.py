from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from marche import commandes, taches

from .aides import EQUIPE, appeler, commande, produit, vendeur
from .conftest import jeton


async def test_un_client_se_fait_oublier(client: AsyncClient) -> None:
    v = await vendeur(client)
    p = await produit(client, v)
    moi = jeton(compte=str(uuid4()))
    passee = await appeler(client, "POST", "/commandes", commande(2000, (p, 1)), moi, 201)
    assert not (await appeler(client, "GET", "/moi/oubli", None, moi))["possible"]
    await appeler(client, "POST", "/moi/oubli", None, moi, 409)
    # Le vendeur non plus ne disparaît pas avec une commande en cours.
    await appeler(client, "POST", "/moi/oubli", None, v.entetes, 409)
    chemin = f"/vendeur/commandes/{passee['parts'][0]['id']}/statut"
    for statut in ("prete", "remise"):
        await appeler(client, "POST", chemin, {"statut": statut}, v.entetes)
    donnees = await appeler(client, "GET", "/moi/donnees", None, moi)
    assert donnees["commandes"][0]["telephone"] == "+22370112233"
    await appeler(client, "POST", "/moi/oubli", None, moi, 204)
    terminees = f"/vendeur/boutiques/{v.id}/commandes?terminees=true"
    vue = (await appeler(client, "GET", terminees, None, v.entetes))[0]
    assert (vue["nom"], vue["telephone"], vue["adresse"]) == ("Client anonymisé", "", "")
    assert vue["total_produits"] == 1500  # la vente reste, pour les comptes du vendeur


async def test_un_vendeur_se_fait_oublier(client: AsyncClient) -> None:
    v = await vendeur(client)
    await produit(client, v)
    await appeler(client, "POST", "/moi/oubli", None, v.entetes, 204)
    assert (await appeler(client, "GET", "/produits"))["total"] == 0
    assert await appeler(client, "GET", "/vendeur/boutiques", None, v.entetes) == []
    fermee = (await appeler(client, "GET", "/equipe/boutiques", None, EQUIPE))[0]
    assert (fermee["statut"], fermee["telephone"]) == ("fermee", "")
    decision = f"/equipe/boutiques/{v.id}/decision"
    await appeler(client, "POST", decision, {"statut": "ouverte"}, EQUIPE, 409)


async def test_le_temps_efface_les_coordonnees(
    app: FastAPI, client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    v = await vendeur(client)
    p = await produit(client, v)
    corps = commande(2000, (p, 1))
    passee = await appeler(client, "POST", "/commandes", corps, None, 201)
    chemin = f"/vendeur/commandes/{passee['parts'][0]['id']}/statut"
    for statut in ("prete", "remise"):
        await appeler(client, "POST", chemin, {"statut": statut}, v.entetes)

    vrai = commandes.maintenant()

    def avancer(jours: int) -> None:
        for module in ("commandes", "donnees", "taches"):
            monkeypatch.setattr(f"marche.{module}.maintenant", lambda: vrai + timedelta(days=jours))

    terminees = f"/vendeur/boutiques/{v.id}/commandes?terminees=true"
    avancer(31)
    vue = (await appeler(client, "GET", terminees, None, EQUIPE))[0]
    assert (vue["nom"], vue["telephone"]) == ("Client", "")

    suivi = f"/commandes/{passee['reference']}"
    cle = {"X-Cle-Suivi": corps["cle"]}
    for jours, nom in ((1000, "Awa Traoré"), (1200, "Client anonymisé")):
        avancer(jours)
        await taches.passer(app.state.sessions, app.state.parametres, None)
        assert (await appeler(client, "GET", suivi, None, cle))["nom"] == nom
