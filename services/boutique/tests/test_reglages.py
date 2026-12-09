"""Réglages du propriétaire : le numéro WhatsApp et le prix des logos se changent depuis la
gestion, par le seul propriétaire (une personne de la gestion qu'aucun poste ne limite)."""

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from boutique.equipe.autorisations import TOUTES
from boutique.models import JournalAudit

from .conftest import jeton
from .test_equipe import GERANT, FauxAnnuaire, annuaire
from .test_postes import creer_poste, id_du_poste, membre_avec_poste

__all__ = ["annuaire"]  # la fixture, importée pour ces tests

REGLAGES = "/api/v1/admin/reglages"
PRIX = {"poitrine": 1_500, "dos": 3_000, "manche": 1_000}


async def test_le_proprietaire_change_le_numero_whatsapp(app: FastAPI, client: AsyncClient) -> None:
    # Rien de réglé : l'interface garde le numéro de sa configuration.
    assert (await client.get("/api/v1/reglages")).json()["whatsapp"] is None

    regle = await client.put(REGLAGES, json={"whatsapp": "76 12 34 56"}, headers=GERANT)
    assert regle.status_code == 200, regle.text
    assert regle.json()["whatsapp"] == "22376123456"
    assert (await client.get("/api/v1/reglages")).json()["whatsapp"] == "22376123456"

    autre = await client.put(REGLAGES, json={"whatsapp": "+33 6 12 34 56 78"}, headers=GERANT)
    assert autre.json()["whatsapp"] == "33612345678"
    faux = await client.put(REGLAGES, json={"whatsapp": "12"}, headers=GERANT)
    assert faux.status_code == 422 and "WhatsApp" in faux.json()["detail"]

    # Vide : retour au numéro de la configuration.
    vide = await client.put(REGLAGES, json={"whatsapp": ""}, headers=GERANT)
    assert vide.json()["whatsapp"] is None
    assert (await client.put(REGLAGES, json={"whatsapp": "1"}, headers=jeton())).status_code == 403
    async with app.state.sessions() as session:
        actions = list(await session.scalars(select(JournalAudit.action)))
    assert actions.count("reglages.whatsapp") == 3


async def test_un_poste_ne_donne_pas_les_reglages_du_proprietaire(
    app: FastAPI, client: AsyncClient, annuaire: FauxAnnuaire
) -> None:
    # Même avec toutes les cases cochées, un poste ne touche ni au numéro ni au prix des logos.
    cree = await creer_poste(client, "Bras droit", [a.value for a in TOUTES])
    assert cree.status_code == 201, cree.text
    _, entetes = await membre_avec_poste(
        client, annuaire, "76 55 66 77", "Fanta", id_du_poste(cree, "Bras droit")
    )
    for adresse, corps in (
        (REGLAGES, {"whatsapp": "76 00 00 01"}),
        (f"{REGLAGES}/vente", {"livraison_offerte_des": 1000, "echange_jours": 7}),
        ("/api/v1/admin/logos/prix", PRIX),
    ):
        refus = await client.put(adresse, json=corps, headers=entetes)
        assert refus.status_code == 403 and "propriétaire" in refus.json()["detail"]
    moi = (await client.get("/api/v1/admin/moi", headers=entetes)).json()
    assert moi["proprietaire"] is False
    assert (await client.get("/api/v1/admin/moi", headers=GERANT)).json()["proprietaire"] is True

    # Ni ne fait d'une autre personne un propriétaire (gestion sans poste).
    annuaire.creer("+22376889900", "Moussa")
    sans_poste = await client.post(
        "/api/v1/admin/equipe",
        json={"telephone": "76 88 99 00", "role": "gestion"},
        headers=entetes,
    )
    assert sans_poste.status_code == 403

    assert (await client.put("/api/v1/admin/logos/prix", json=PRIX, headers=GERANT)).json() == PRIX
