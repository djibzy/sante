"""Commande offerte : destinataire, carte imprimée, et rien à payer pour la personne qui reçoit."""

from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pypdf import PdfReader
from sqlalchemy import select, text

from boutique.commandes import cadeau as regles
from boutique.entretien import entretenir
from boutique.models import Commande, Notification

from .aides import ADRESSE, commander, ligne, zone
from .conftest import jeton

ADMIN = jeton(["boutique:admin"])
CADEAU = {
    "destinataire": "Awa Sidibé",
    "telephone": "66 11 22 33",
    "carte": "bravo",
    "message": "Bravo pour ton diplôme !",
    "signature": "De la part de Moussa",
}


async def offrir(client: AsyncClient, livre: bool = True, **autres: Any) -> Any:
    livraison: dict[str, Any] = {"mode": "retrait"}
    if livre:
        livraison = {"mode": "livraison", "zone_id": await zone(client), "adresse": ADRESSE}
    return await client.post(
        "/api/v1/commandes",
        json={
            "client": {"nom": "Moussa Keïta", "telephone": "76 12 34 56"},
            "livraison": livraison,
            "lignes": [await ligne(client, "trousse-du-soignant")],
            "cadeau": {**CADEAU, **autres},
        },
    )


async def statut(client: AsyncClient, reference: str, nouveau: str, **autres: Any) -> Any:
    return await client.post(
        f"/api/v1/admin/commandes/{reference}/statut",
        json={"statut": nouveau, **autres},
        headers=ADMIN,
    )


async def test_un_cadeau_livre_part_entierement_paye(app: FastAPI, client: AsyncClient) -> None:
    creee = await offrir(client)
    assert creee.status_code == 201, creee.text
    commande = creee.json()["commande"]
    reference = commande["reference"]
    assert commande["cadeau"] == {**CADEAU, "telephone": "+22366112233"}
    assert commande["nom_client"] == "Moussa Keïta"

    for etape in ("confirmee", "prete"):
        assert (await statut(client, reference, etape)).status_code == 200
    livreur = await client.post(
        "/api/v1/admin/livreurs",
        json={"nom": "Moussa Konaté", "telephone": "76 55 44 33"},
        headers=ADMIN,
    )
    depart = {"livreur_id": livreur.json()["id"]}
    for arrivee in ("en_livraison", "livree"):
        refus = await statut(client, reference, arrivee, **depart)
        assert refus.status_code == 409 and "cadeau" in refus.json()["detail"]

    await client.post(
        f"/api/v1/admin/commandes/{reference}/paiements",
        json={"montant": commande["total"], "moyen": "orange_money"},
        headers=ADMIN,
    )
    assert (await statut(client, reference, "en_livraison", **depart)).status_code == 200

    # Le livreur remet le cadeau à la personne qui le reçoit, sans rien encaisser.
    [arret] = (await client.get("/api/v1/admin/livraisons", headers=ADMIN)).json()
    assert (arret["client"], arret["telephone"]) == ("Awa Sidibé", "+22366112233")
    assert (arret["offert_par"], arret["telephone_acheteur"]) == ("Moussa Keïta", "+22376123456")
    assert arret["reste_a_payer"] == 0

    async with app.state.sessions() as session:
        sms = list(await session.scalars(select(Notification)))
    assert "+22366112233" not in {n.destinataire for n in sms}  # la surprise reste entière
    [route] = [n.message for n in sms if "en route" in n.message]
    assert "commande cadeau" in route and "payer" not in route.lower()


async def test_sans_numero_le_livreur_appelle_l_acheteur(client: AsyncClient) -> None:
    reference = (await offrir(client, telephone=" ")).json()["commande"]["reference"]
    for etape in ("confirmee", "prete"):
        await statut(client, reference, etape)
    [arret] = (await client.get("/api/v1/admin/livraisons", headers=ADMIN)).json()
    assert (arret["client"], arret["telephone"]) == ("Awa Sidibé", "+22376123456")


async def test_un_cadeau_a_retirer_se_paie_au_retrait(client: AsyncClient) -> None:
    reference = (await offrir(client, livre=False)).json()["commande"]["reference"]
    for etape in ("confirmee", "prete", "livree"):
        assert (await statut(client, reference, etape)).status_code == 200


async def test_carte_a_imprimer(client: AsyncClient) -> None:
    creee = (await offrir(client, message="Bravo 💙 .\nI ni ce, ɲɔgɔn !")).json()["commande"]
    adresse = f"/api/v1/admin/commandes/{creee['reference']}/carte.pdf"
    assert (await client.get(adresse)).status_code == 401
    assert (await client.get(adresse, headers=jeton())).status_code == 403
    carte = await client.get(adresse, headers=ADMIN)
    assert carte.status_code == 200 and carte.headers["content-type"] == "application/pdf"
    recto, verso = (p.extract_text() for p in PdfReader(BytesIO(carte.content)).pages)
    assert "Bravo" in recto
    for attendu in ("Pour Awa Sidibé", "Bravo.", "ɲɔgɔn", "De la part de Moussa"):
        assert attendu in verso
    assert "FCFA" not in recto + verso

    pour_soi = (await commander(client, [await ligne(client, "affiche-a2")]))["commande"]
    assert pour_soi["cadeau"] is None
    absente = await client.get(
        f"/api/v1/admin/commandes/{pour_soi['reference']}/carte.pdf", headers=ADMIN
    )
    assert absente.status_code == 404


@pytest.mark.parametrize(
    "erreur",
    [
        {"destinataire": "🎁🎁"},
        {"telephone": "12"},
        {"carte": "inconnue"},
        {"message": "x" * 301},
        {"message": "a\n" * 9 + "a"},
    ],
)
async def test_cadeau_refuse(client: AsyncClient, erreur: dict[str, str]) -> None:
    assert (await offrir(client, **erreur)).status_code == 422


def test_un_long_message_tient_au_verso() -> None:
    mots = "Merci infiniment " * 17
    vue = regles.CadeauVue(
        destinataire="A" * 120,
        telephone=None,
        carte=regles.Carte.ANNIVERSAIRE,
        message="\n".join([*("m",) * 7, mots[:286]]),
        signature="S" * 60,
    )
    assert len(PdfReader(BytesIO(regles.carte_pdf(vue))).pages) == 2


def test_les_cartes_du_site_sont_celles_de_l_imprimeur() -> None:
    site = Path(__file__).resolve().parents[3] / "web/boutique/public/cartes"
    for carte in regles.Carte:
        dessin = f"{carte.value}.svg"
        assert (site / dessin).read_bytes() == (regles.RESSOURCES / "cartes" / dessin).read_bytes()


async def test_le_cadeau_s_efface_avec_la_commande(app: FastAPI, client: AsyncClient) -> None:
    reference = (await offrir(client)).json()["commande"]["reference"]
    await statut(client, reference, "annulee")
    async with app.state.sessions() as session:
        await session.execute(text("UPDATE commandes SET modifie_le = now() - interval '4 years'"))
        await session.commit()
    assert (await entretenir(app.state.sessions)).commandes == 1
    async with app.state.sessions() as session:
        assert (await session.scalars(select(Commande.cadeau))).all() == [None]
