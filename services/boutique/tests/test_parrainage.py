"""Parrainage et favoris du compte."""

from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from boutique.models import CodePromo, Notification

from .aides import avancer, commander, ligne
from .conftest import jeton

ADMIN = jeton(["boutique:admin"])


async def regler(client: AsyncClient, pourcent: int | None) -> None:
    reponse = await client.put(
        "/api/v1/admin/reglages/parrainage", json={"pourcent": pourcent}, headers=ADMIN
    )
    assert reponse.status_code == 200, reponse.text


async def acheter(client: AsyncClient, telephone: str, code: str) -> Any:
    return await client.post(
        "/api/v1/commandes",
        json={
            "client": {"nom": "Fanta Diallo", "telephone": telephone},
            "livraison": {"mode": "retrait"},
            "lignes": [await ligne(client, "kit-hygiene")],
            "code_promo": code,
        },
    )


async def test_une_collegue_commande_chacune_a_sa_reduction(
    app: FastAPI, client: AsyncClient
) -> None:
    awa = jeton(nom="Awa Traoré")

    async def mien() -> Any:
        return (await client.get("/api/v1/parrainage", headers=awa)).json()

    assert (await mien())["pourcent"] is None  # éteint tant que rien n'est réglé
    await regler(client, 10)
    assert (await mien())["code"] is None  # rien reçu encore
    sienne = await commander(client, [await ligne(client, "kit-hygiene")], entetes=awa)
    await avancer(client, sienne["commande"]["reference"], ADMIN, "confirmee", "prete", "livree")
    code = (await mien())["code"]
    assert code.startswith("AMI-") and (await mien())["code"] == code

    propre = await acheter(client, "76 12 34 56", code)
    assert propre.status_code == 422 and "propre code" in propre.json()["detail"]
    fanta = (await acheter(client, "66 00 00 01", code)).json()["commande"]
    assert fanta["remise"] == 750
    encore = await acheter(client, "66 00 00 01", code)
    assert encore.status_code == 422 and "première commande" in encore.json()["detail"]

    assert (await mien())["remerciements"] == []
    await avancer(client, fanta["reference"], ADMIN, "confirmee", "prete", "livree")
    vue = await mien()
    [merci] = vue["remerciements"]
    assert (vue["commandes"], merci["pourcent"]) == (1, 10)
    async with app.state.sessions() as session:
        sms = list(
            await session.scalars(
                select(Notification.message).where(Notification.message.contains(merci["code"]))
            )
        )
    assert len(sms) == 1 and "Fanta" not in sms[0]
    autre = await acheter(client, "66 00 00 09", merci["code"])
    assert autre.status_code == 422
    gagne = await acheter(client, "76 12 34 56", merci["code"])
    assert gagne.status_code == 201 and gagne.json()["commande"]["remise"] == 750
    assert (await mien())["remerciements"] == []

    await regler(client, None)
    eteint = await acheter(client, "66 00 00 02", code)
    assert eteint.status_code == 422


async def test_les_favoris_suivent_le_compte(client: AsyncClient) -> None:
    awa = jeton(nom="Awa Traoré")
    choix = ["kit-hygiene", "tunique-col-v", "article-disparu", "kit-hygiene"]
    ecrits = await client.put("/api/v1/mes-favoris", json={"slugs": choix}, headers=awa)
    assert ecrits.json()["slugs"] == ["kit-hygiene", "tunique-col-v"]
    await client.put("/api/v1/mes-favoris", json={"slugs": ["tunique-col-v"]}, headers=awa)
    assert (await client.get("/api/v1/mes-favoris", headers=awa)).json()["slugs"] == [
        "tunique-col-v"
    ]
    assert (await client.get("/api/v1/mes-favoris", headers=jeton())).json()["slugs"] == []
    assert (await client.get("/api/v1/mes-favoris")).status_code == 401


async def test_l_oubli_efface_favoris_et_codes(app: FastAPI, client: AsyncClient) -> None:
    awa = jeton(nom="Awa Traoré")
    await regler(client, 10)
    sienne = await commander(client, [await ligne(client, "kit-hygiene")], entetes=awa)
    await avancer(client, sienne["commande"]["reference"], ADMIN, "confirmee", "prete", "livree")
    code = (await client.get("/api/v1/parrainage", headers=awa)).json()["code"]
    await client.put("/api/v1/mes-favoris", json={"slugs": ["kit-hygiene"]}, headers=awa)
    export = (await client.get("/api/v1/mes-donnees", headers=awa)).json()
    assert len(export["favoris"]) == 1
    assert export["parrainage"] == [{"code": code, "origine": "parrainage"}]
    assert (await client.post("/api/v1/mes-donnees/oubli", headers=awa)).status_code == 200
    assert (await client.get("/api/v1/mes-favoris", headers=awa)).json()["slugs"] == []
    async with app.state.sessions() as session:
        garde = await session.scalar(select(CodePromo).where(CodePromo.code == code))
    assert (garde.telephone, garde.client_id, garde.est_actif) == (None, None, False)
