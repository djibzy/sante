"""Studio : l'offre (pages, contenus, site, identité) et la demande d'une structure."""

from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient

from .aides import GESTION, sms
from .test_demandes import DEMANDE

STUDIO: dict[str, Any] = {
    **{c: v for c, v in DEMANDE.items() if c not in ("volumes", "collectes_par_semaine")},
    "service": "gestion_pages",
    "besoins": {
        "canaux": ["facebook", "whatsapp", "facebook"],
        "publications_par_mois": 12,
        "echeance": "  avant la journée de   dépistage ",
    },
    "message": "Notre page n'a rien publié depuis six mois.",
}


async def test_l_offre_du_studio(client: AsyncClient) -> None:
    offre = (await client.get("/api/v1/offre")).json()
    assert [s["code"] for s in offre["services"]] == [
        "entretien_linge",
        "gestion_pages",
        "creation_contenus",
        "site_web",
        "identite_visuelle",
    ]
    studio = {s["code"]: s for s in offre["studio"]}
    assert list(studio) == ["gestion_pages", "creation_contenus", "site_web", "identite_visuelle"]
    assert studio["gestion_pages"]["libelle_forme"] == "Forfait mensuel"
    assert studio["site_web"]["forme"] == "projet"
    assert {"code": "whatsapp", "libelle": "WhatsApp Business"} in offre["canaux"]
    assert "Aucun patient" in offre["aucun_patient"]


async def test_une_structure_demande_au_studio(app: FastAPI, client: AsyncClient) -> None:
    app.state.parametres.telephones_equipe = ["+22370000099"]
    reponse = await client.post("/api/v1/demandes", json=STUDIO)
    assert reponse.status_code == 201, reponse.text
    assert reponse.json()["message"] == "Merci ! Nous vous rappelons pour parler de votre projet."
    reference = reponse.json()["reference"]
    messages = [n.message for n in await sms(app)]
    assert messages[0].endswith(
        "(gestion des pages et réseaux). Nous vous rappelons pour parler de votre projet."
    )
    assert messages[1].endswith(", studio : gestion des pages et réseaux.")

    vue = (await client.get(f"/api/v1/admin/demandes/{reference}", headers=GESTION)).json()
    assert vue["du_studio"] is True
    assert vue["libelle_service"] == "Gestion des pages et réseaux"
    assert vue["besoins"] == {
        "canaux": ["facebook", "whatsapp"],
        "publications_par_mois": 12,
        "echeance": "avant la journée de dépistage",
    }
    assert vue["volumes"] == {} and vue["pieces_par_semaine"] == 0

    # Le contrat d'un service du studio ne se signe pas encore comme celui du linge.
    contrat = {
        "demande_id": vue["id"],
        "structure": vue["structure"],
        "type_structure": "clinique",
        "contact": vue["contact"],
        "telephone": vue["telephone"],
        "adresse": "Badalabougou",
        "formule": "forfait",
        "forfait_mensuel": 75_000,
        "debut_le": "2026-12-15",
    }
    refus = await client.post("/api/v1/admin/contrats", json=contrat, headers=GESTION)
    assert refus.status_code == 409
    assert "studio" in refus.json()["detail"]


async def test_sans_besoin_detaille(client: AsyncClient) -> None:
    corps = {**STUDIO, "service": "site_web", "telephone": "76 99 88 77"}
    del corps["besoins"]
    reponse = await client.post("/api/v1/demandes", json=corps)
    assert reponse.status_code == 201, reponse.text
    vue = (
        await client.get(f"/api/v1/admin/demandes/{reponse.json()['reference']}", headers=GESTION)
    ).json()
    assert vue["besoins"] == {"canaux": [], "publications_par_mois": None, "echeance": ""}


async def test_chaque_service_ses_champs(client: AsyncClient) -> None:
    avec_du_linge = {**STUDIO, "volumes": {"drap": 10}}
    assert (await client.post("/api/v1/demandes", json=avec_du_linge)).status_code == 422
    linge_avec_besoins = {**DEMANDE, "besoins": {"canaux": ["facebook"]}}
    assert (await client.post("/api/v1/demandes", json=linge_avec_besoins)).status_code == 422
    canal_inconnu = {**STUDIO, "besoins": {"canaux": ["myspace"]}}
    assert (await client.post("/api/v1/demandes", json=canal_inconnu)).status_code == 422


async def test_la_gestion_trie_par_service(client: AsyncClient) -> None:
    await client.post("/api/v1/demandes", json={**DEMANDE, "telephone": "76 10 10 10"})
    await client.post("/api/v1/demandes", json={**STUDIO, "telephone": "76 20 20 20"})
    page = (
        await client.get(
            "/api/v1/admin/demandes",
            params={"service": ["gestion_pages", "site_web"]},
            headers=GESTION,
        )
    ).json()
    assert [d["service"] for d in page["elements"]] == ["gestion_pages"]
