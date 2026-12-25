"""Livrer hors de Bamako (payé d'avance), remboursement dit au client, message WhatsApp."""

from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from boutique.models import Notification

from .aides import ADRESSE, avancer, commander, ligne
from .conftest import jeton

ADMIN = jeton(["boutique:admin"])
KAYES = {
    "slug": "kayes",
    "nom": "Kayes",
    "frais": 3_500,
    "delai_jours": 3,
    "payee_d_avance": True,
    "precisions": "À retirer au bureau de la compagnie de transport",
}


async def test_une_region_se_paie_avant_le_depart(app: FastAPI, client: AsyncClient) -> None:
    zone = (await client.post("/api/v1/admin/zones-livraison", json=KAYES, headers=ADMIN)).json()
    publiques = (await client.get("/api/v1/zones-livraison")).json()
    assert next(z for z in publiques if z["slug"] == "kayes")["payee_d_avance"] is True
    creee = await commander(
        client,
        [await ligne(client, "kit-hygiene")],
        livraison={"mode": "livraison", "zone_id": zone["id"], "adresse": ADRESSE},
    )
    commande = creee["commande"]
    assert (commande["zone_payee_d_avance"], commande["zone_precisions"]) == (
        True,
        KAYES["precisions"],
    )
    reference = commande["reference"]
    await avancer(client, reference, ADMIN, "confirmee", "prete")
    chemin = f"/api/v1/admin/commandes/{reference}"
    refus = await client.post(f"{chemin}/statut", json={"statut": "en_livraison"}, headers=ADMIN)
    assert refus.status_code == 409
    assert "se paie d'avance" in refus.json()["detail"]
    paye = await client.post(
        f"{chemin}/paiements",
        json={"montant": commande["total"], "moyen": "orange_money"},
        headers=ADMIN,
    )
    assert paye.status_code == 200
    await avancer(client, reference, ADMIN, "en_livraison")
    async with app.state.sessions() as session:
        textes = list(await session.scalars(select(Notification.message)))
    assert any("avant la livraison" in t for t in textes)
    assert not any("en route" in t and "A payer" in t for t in textes)


async def test_modifier_une_zone_sans_effacer_ses_champs(client: AsyncClient) -> None:
    zone = (await client.post("/api/v1/admin/zones-livraison", json=KAYES, headers=ADMIN)).json()
    change = await client.patch(
        f"/api/v1/admin/zones-livraison/{zone['id']}",
        json={"frais": 4_000, "nom": None, "est_active": False},
        headers=ADMIN,
    )
    assert change.status_code == 200, change.text
    assert (change.json()["frais"], change.json()["nom"]) == (4_000, "Kayes")
    assert "kayes" not in {z["slug"] for z in (await client.get("/api/v1/zones-livraison")).json()}


async def test_le_client_sait_ce_qu_on_lui_doit(client: AsyncClient) -> None:
    creee = await commander(client, [await ligne(client, "kit-hygiene")])
    reference, cle = creee["commande"]["reference"], creee["cle_suivi"]
    await avancer(client, reference, ADMIN, "confirmee")
    await client.post(
        f"/api/v1/admin/commandes/{reference}/paiements",
        json={"montant": 5_000, "moyen": "especes"},
        headers=ADMIN,
    )
    await avancer(client, reference, ADMIN, "annulee")
    suivi = (await client.get(f"/api/v1/suivi/{reference}", params={"cle": cle})).json()
    assert suivi["du_au_client"] == 5_000


async def test_prevenir_sur_whatsapp(app: FastAPI, client: AsyncClient) -> None:
    app.state.parametres.url_publique = "https://bibou.example"
    creee = await commander(client, [await ligne(client, "kit-hygiene")])
    reference, cle = creee["commande"]["reference"], creee["cle_suivi"]
    await avancer(client, reference, ADMIN, "confirmee", "prete")

    async def message() -> Any:
        reponse = await client.post(f"/api/v1/admin/commandes/{reference}/whatsapp", headers=ADMIN)
        assert reponse.status_code == 200, reponse.text
        return reponse.json()

    recu = await message()
    assert recu["numero"] == "22376123456"
    assert recu["texte"].startswith("Bonjour Aminata, c'est Bibou. Votre commande")
    assert "est prête" in recu["texte"] and "7 500 FCFA" in recu["texte"]

    async def ouvre(lien_ou_cle: str) -> int:
        cle_lue = parse_qs(urlsplit(lien_ou_cle).query).get("cle", [lien_ou_cle])[0]
        reponse = await client.get(f"/api/v1/suivi/{reference}", params={"cle": cle_lue})
        return reponse.status_code

    premier = recu["texte"].rsplit(" ", 1)[1]
    assert premier.startswith("https://bibou.example/suivi/")
    second = (await message())["texte"].rsplit(" ", 1)[1]
    # Le lien du client et les liens envoyés s'ouvrent tous ; une clé inventée, non.
    assert [await ouvre(x) for x in (cle, premier, second, "x" * 24)] == [200, 200, 200, 404]


@pytest.mark.parametrize("roles", [["boutique:atelier"], []])
async def test_whatsapp_reserve_a_la_gestion(client: AsyncClient, roles: list[str]) -> None:
    creee = await commander(client, [await ligne(client, "kit-hygiene")])
    reference = creee["commande"]["reference"]
    refus = await client.post(f"/api/v1/admin/commandes/{reference}/whatsapp", headers=jeton(roles))
    assert refus.status_code == 403
