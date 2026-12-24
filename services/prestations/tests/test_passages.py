"""Passages oubliés, collectes à prévoir, jours fériés, ordre de la route."""

from datetime import date
from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient

from prestations import feries

from .aides import LUNDI, TERRAIN, appel, contrat, enlever, journal
from .conftest import Horloge


async def oublies(client: AsyncClient) -> list[tuple[str, str]]:
    tournee = await appel(client, "GET", "/tournee", entetes=TERRAIN)
    return [(o["contrat"]["structure"], o["jour"]) for o in tournee["oublies"]]


async def test_un_passage_oublie_reste_visible_jusqu_a_sa_suite(
    app: FastAPI, client: AsyncClient, horloge: Horloge
) -> None:
    ct = await contrat(client)  # lundi et jeudi, depuis le lundi 16
    assert await oublies(client) == []  # aujourd'hui n'est pas encore oublié
    horloge.au(2026, 11, 24)
    assert [j for _, j in await oublies(client)] == ["2026-11-16", "2026-11-19", "2026-11-23"]
    await enlever(client, ct["id"], jour=LUNDI, drap=3)  # saisie en retard
    rien = {"contrat_id": ct["id"], "jour": "2026-11-19", "motif": "Structure fermée"}
    await appel(client, "POST", "/tournee/annulations", rien, entetes=TERRAIN)
    assert [j for _, j in await oublies(client)] == ["2026-11-23"]

    corps = {"contrat_id": ct["id"], "jour": "2026-11-23"}
    prevue = await appel(client, "POST", "/tournee/rattrapage", corps, entetes=TERRAIN)
    assert (prevue["statut"], prevue["prevue_le"]) == ("prevue", "2026-11-24")
    assert await oublies(client) == []
    tournee = await appel(client, "GET", "/tournee", entetes=TERRAIN)
    assert [p["collecte"]["reference"] for p in tournee["passages"]] == [prevue["reference"]]
    assert "collecte.reportee" in await journal(app)
    passe = {**corps, "nouveau_jour": "2026-11-20"}
    await appel(client, "POST", "/tournee/rattrapage", passe, attendu=422, entetes=TERRAIN)
    enlevee = {**corps, "jour": "2026-11-16"}
    await appel(client, "POST", "/tournee/rattrapage", enlevee, attendu=409, entetes=TERRAIN)


async def test_ni_suspension_ni_nouveau_calendrier_ni_ferie_ne_sont_des_oublis(
    client: AsyncClient, horloge: Horloge
) -> None:
    horloge.au(2026, 12, 14)
    suspendue = await contrat(client, structure="Suspendue", jours_collecte=[1, 2, 3, 4, 5, 6])
    changee = await contrat(client, structure="Changée", jours_collecte=[1])
    horloge.au(2026, 12, 15)
    await appel(
        client, "PATCH", f"/admin/contrats/{suspendue['reference']}", {"statut": "suspendu"}
    )
    horloge.au(2026, 12, 23)
    modifier = f"/admin/contrats/{changee['reference']}"
    await appel(client, "PATCH", modifier, {"jours_collecte": [4, 5]})
    await appel(client, "PATCH", modifier, {"jours_collecte": [4, 5], "notes": "Relu"})
    horloge.au(2026, 12, 28)
    # Le jeudi 24 ; pas le vendredi 25 (Noël), ni les lundis d'avant le changement.
    assert await oublies(client) == [("Suspendue", "2026-12-14"), ("Changée", "2026-12-24")]
    noel = await appel(client, "GET", "/tournee", entetes=TERRAIN, jour="2026-12-25")
    assert noel["ferie"] == "Noël"


async def test_une_collecte_demandee_et_jamais_faite_est_oubliee(
    client: AsyncClient, horloge: Horloge
) -> None:
    ct = await contrat(client, jours_collecte=[])
    choix = await appel(client, "GET", "/tournee/contrats", entetes=TERRAIN)
    assert [c["structure"] for c in choix] == ["Clinique Pasteur"] and "tarifs" not in choix[0]
    corps = {"contrat_id": ct["id"], "prevue_le": "2026-11-17", "observations": "Urgent"}
    await appel(client, "POST", "/collectes/ponctuelles", corps, attendu=201, entetes=TERRAIN)
    horloge.au(2026, 11, 18)
    assert await oublies(client) == [("Clinique Pasteur", "2026-11-17")]
    report = {"contrat_id": ct["id"], "jour": "2026-11-17", "nouveau_jour": "2026-11-20"}
    prevue = await appel(client, "POST", "/tournee/rattrapage", report, entetes=TERRAIN)
    assert (prevue["prevue_le"], prevue["observations"]) == ("2026-11-20", "Urgent")


async def test_les_jours_feries_repoussent_le_retour(client: AsyncClient, horloge: Horloge) -> None:
    ct = await contrat(client, delai_retour_jours=2)
    horloge.au(2026, 12, 24)
    bon = await enlever(client, ct["id"], jour=date(2026, 12, 24), drap=1)
    assert bon["retour_prevu_le"] == "2026-12-28"  # ni Noël, ni dimanche
    # Une fête annoncée se saisit, puis se retire.
    fete = {"jour": "2026-12-28", "nom": "Fête annoncée"}
    await appel(client, "POST", "/admin/jours-feries", fete, attendu=201)
    bon = await enlever(client, ct["id"], jour=date(2026, 12, 24), drap=1)
    assert bon["retour_prevu_le"] == "2026-12-29"
    jours: list[dict[str, Any]] = await appel(client, "GET", "/admin/jours-feries", annee=2026)
    assert {"jour": "2026-04-06", "nom": "Lundi de Pâques", "saisi": False} in jours
    assert {**fete, "saisi": True} in jours
    await appel(client, "DELETE", "/admin/jours-feries/2026-12-28", attendu=204)
    await appel(client, "DELETE", "/admin/jours-feries/2026-12-25", attendu=404)


def test_lundi_de_paques() -> None:
    assert [feries.lundi_de_paques(a) for a in (2024, 2025, 2026, 2027)] == [
        date(2024, 4, 1),
        date(2025, 4, 21),
        date(2026, 4, 6),
        date(2027, 3, 29),
    ]


async def test_l_ordre_de_la_route(client: AsyncClient, horloge: Horloge) -> None:
    ids = {
        nom: (await contrat(client, structure=nom, jours_collecte=jours))["id"]
        for nom, jours in (("A lundi", [1]), ("B mardi", [2]), ("C lundi", [1]), ("D lundi", [1]))
    }

    async def ordre(jour: str) -> list[str]:
        tournee = await appel(client, "GET", "/tournee", entetes=TERRAIN, jour=jour)
        return [p["contrat"]["structure"] for p in tournee["passages"]]

    assert await ordre("2026-11-16") == ["A lundi", "C lundi", "D lundi"]
    voulu = {"contrats": [ids["D lundi"], ids["A lundi"], ids["C lundi"]]}
    await appel(client, "PUT", "/tournee/ordre", voulu, attendu=204, entetes=TERRAIN)
    assert await ordre("2026-11-16") == ["D lundi", "A lundi", "C lundi"]
    assert await ordre("2026-11-17") == ["B mardi"]
    # Une structure signée ensuite vient après les autres.
    await contrat(client, structure="0 nouvelle", jours_collecte=[1])
    assert await ordre("2026-11-16") == ["D lundi", "A lundi", "C lundi", "0 nouvelle"]


async def test_position_sur_la_carte(client: AsyncClient) -> None:
    ct = await contrat(client, position_carte="12.6392, -8.0029")
    chemin = f"/admin/contrats/{ct['reference']}"
    await appel(client, "PATCH", chemin, {"position_carte": "https://maps.app.goo.gl/abc"})
    await appel(client, "PATCH", chemin, {"position_carte": "javascript:alert(1)"}, attendu=422)
    tournee = await appel(client, "GET", "/tournee", entetes=TERRAIN, jour=LUNDI.isoformat())
    assert tournee["passages"][0]["contrat"]["position_carte"] == "https://maps.app.goo.gl/abc"
