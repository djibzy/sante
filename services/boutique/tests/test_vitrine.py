"""Vitrine : conseils, « Ils nous font confiance », avant / après la broderie, bannières."""

from datetime import timedelta
from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from boutique.models import JournalAudit
from boutique.promotions.fin import aujourd_hui

from .conftest import jeton
from .test_equipe import GERANT
from .test_photos import photo

CLIENT = jeton()


def fichier() -> dict[str, Any]:
    return {"fichier": ("p.jpg", photo(taille=(1200, 400)), "image/jpeg")}


async def actions(app: FastAPI) -> list[str]:
    async with app.state.sessions() as session:
        return list(await session.scalars(select(JournalAudit.action)))


async def test_un_conseil_du_brouillon_a_la_publication(app: FastAPI, client: AsyncClient) -> None:
    corps = {
        "titre": "Entretenir sa blouse : lavage à 60 °C",
        "resume": "Trois gestes pour qu'une blouse reste blanche et garde sa broderie.",
        "corps": "## Le lavage\n\nÀ 60 °C, sur l'envers.\n\n"
        "- Pas de javel sur la broderie\n- Repasser sur l'envers",
    }
    cree = await client.post("/api/v1/admin/conseils", json=corps, headers=GERANT)
    assert cree.status_code == 201, cree.text
    conseil = cree.json()
    assert conseil["slug"] == "entretenir-sa-blouse-lavage-a-60-c"
    assert conseil["publie_le"] is None
    # Un brouillon ne se voit pas.
    assert (await client.get("/api/v1/conseils")).json() == []
    assert (await client.get(f"/api/v1/conseils/{conseil['slug']}")).status_code == 404

    adresse = f"/api/v1/admin/conseils/{conseil['id']}"
    publie = await client.patch(adresse, json={"publie": True}, headers=GERANT)
    assert publie.json()["publie_le"] is not None
    image = await client.post(f"{adresse}/photo", files=fichier(), headers=GERANT)
    assert image.json()["image"].startswith("/medias/produits/")
    (liste,) = (await client.get("/api/v1/conseils")).json()
    assert liste["titre"] == corps["titre"] and "corps" not in liste
    detail = (await client.get(f"/api/v1/conseils/{conseil['slug']}")).json()
    assert detail["corps"].startswith("## Le lavage")

    # Même titre : un autre slug.
    second = await client.post("/api/v1/admin/conseils", json=corps, headers=GERANT)
    assert second.json()["slug"] == "entretenir-sa-blouse-lavage-a-60-c-2"

    assert (await client.patch(adresse, json={"publie": False}, headers=GERANT)).status_code == 200
    assert (await client.get("/api/v1/conseils")).json() == []
    assert (await client.delete(adresse, headers=GERANT)).status_code == 204
    assert (await client.get("/api/v1/admin/conseils", headers=CLIENT)).status_code == 403
    journal = await actions(app)
    for action in ("conseil.cree", "conseil.modifie", "conseil.photo", "conseil.supprime"):
        assert action in journal


async def test_structures_clientes_avec_leur_accord(app: FastAPI, client: AsyncClient) -> None:
    sans_accord = {"nom": "Clinique Pasteur", "accord": False}
    adresse = "/api/v1/admin/structures-clientes"
    assert (await client.post(adresse, json=sans_accord, headers=GERANT)).status_code == 422
    corps = {"nom": " Clinique  Pasteur ", "ville": "Bamako", "accord": True}
    assert (await client.post(adresse, json=corps, headers=CLIENT)).status_code == 403
    ajoutee = await client.post(adresse, json=corps, headers=GERANT)
    assert ajoutee.status_code == 201, ajoutee.text
    structure = ajoutee.json()
    logo = await client.post(f"{adresse}/{structure['id']}/logo", files=fichier(), headers=GERANT)
    assert logo.json()["logo"].startswith("/medias/produits/")
    (vue,) = (await client.get("/api/v1/vitrine")).json()["structures"]
    assert (vue["nom"], vue["ville"]) == ("Clinique Pasteur", "Bamako")
    assert (await client.delete(f"{adresse}/{structure['id']}", headers=GERANT)).status_code == 204
    assert (await client.get("/api/v1/vitrine")).json()["structures"] == []
    assert "structure_cliente.retiree" in await actions(app)


async def test_avant_apres_la_broderie(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/vitrine")).json()["avant_apres"] == {
        "avant": None,
        "apres": None,
    }
    assert (
        await client.post("/api/v1/admin/broderie/pendant", files=fichier(), headers=GERANT)
    ).status_code == 422
    for cote in ("avant", "apres"):
        envoi = await client.post(f"/api/v1/admin/broderie/{cote}", files=fichier(), headers=GERANT)
        assert envoi.status_code == 200, envoi.text
    vue = (await client.get("/api/v1/vitrine")).json()["avant_apres"]
    assert vue["avant"] and vue["apres"] and vue["avant"] != vue["apres"]
    vide = await client.delete("/api/v1/admin/broderie", headers=GERANT)
    assert vide.json() == {"avant": None, "apres": None}


async def test_bannieres_du_jour(app: FastAPI, client: AsyncClient) -> None:
    jour = aujourd_hui()
    adresse = "/api/v1/admin/bannieres"
    for lien in ("javascript:alert(1)", "//ailleurs.net", "http://site.ml"):
        corps = {"titre": "Campagne", "lien": lien}
        assert (await client.post(adresse, json=corps, headers=GERANT)).status_code == 422
    a_l_envers = {
        "titre": "Campagne",
        "lien": "/rayons/campagnes",
        "debut": str(jour),
        "fin": str(jour - timedelta(1)),
    }
    assert (await client.post(adresse, json=a_l_envers, headers=GERANT)).status_code == 422

    haut = (
        await client.post(
            adresse,
            json={"titre": "Kits de campagne", "lien": "/rayons/campagnes", "fin": str(jour)},
            headers=GERANT,
        )
    ).json()
    cote = (
        await client.post(
            adresse,
            json={
                "titre": "Formation",
                "lien": "https://formation.exemple.ml",
                "emplacement": "cote",
            },
            headers=GERANT,
        )
    ).json()
    plus_tard = (
        await client.post(
            adresse,
            json={"titre": "Bientôt", "lien": "/", "debut": str(jour + timedelta(3))},
            headers=GERANT,
        )
    ).json()
    # Sans image, rien ne se voit.
    assert (await client.get("/api/v1/vitrine")).json()["bannieres"] == []
    for b in (haut, cote, plus_tard):
        await client.post(f"{adresse}/{b['id']}/image", files=fichier(), headers=GERANT)
    vues = (await client.get("/api/v1/vitrine")).json()["bannieres"]
    assert [(b["titre"], b["emplacement"]) for b in vues] == [
        ("Kits de campagne", "haut"),
        ("Formation", "cote"),
    ]
    gestion = {b["titre"]: b for b in (await client.get(adresse, headers=GERANT)).json()}
    assert gestion["Bientôt"]["visible"] is False and gestion["Formation"]["visible"] is True

    await client.patch(f"{adresse}/{haut['id']}", json={"est_active": False}, headers=GERANT)
    assert [b["titre"] for b in (await client.get("/api/v1/vitrine")).json()["bannieres"]] == [
        "Formation"
    ]
    assert (await client.delete(f"{adresse}/{cote['id']}", headers=GERANT)).status_code == 204
    assert (await client.get(adresse, headers=CLIENT)).status_code == 403
    assert "banniere.supprimee" in await actions(app)
