"""Une fiche ne paraît qu'après une vérification complète, et revient dans la file."""

from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select

from annuaire.models import JournalAudit

from .aides import (
    GESTION,
    POINTS,
    VERIFICATRICE,
    ajouter,
    appeler,
    chercher,
    en_ligne,
    fiche,
    verifier,
)
from .conftest import Comptes, Horloge, jeton


async def file(client: AsyncClient) -> list[str]:
    lignes = await appeler(client, "GET", "/equipe/centres?a_verifier=true", None, VERIFICATRICE)
    return [c["nom"] for c in lignes]


async def test_rien_en_ligne_sans_verification(
    app: FastAPI, client: AsyncClient, horloge: Horloge
) -> None:
    centre = await ajouter(client)
    assert centre["statut"] == "brouillon"
    assert await chercher(client) == []
    await appeler(client, "GET", f"/centres/{centre['id']}", attendu=404)
    await appeler(
        client, "POST", f"/centres/{centre['id']}/signalements", {"motif": "lieu"}, attendu=404
    )
    await verifier(client, centre["id"], 422, confirmes=POINTS[:-1])
    assert await chercher(client) == []

    corrige = await verifier(client, centre["id"], telephone="20 22 00 09")
    assert (corrige["statut"], corrige["telephone"]) == ("en_ligne", "+22320220009")
    assert await chercher(client) == ["CSCom d'essai"]
    # En ligne, on ne corrige plus sans vérifier.
    chemin = f"/equipe/centres/{centre['id']}"
    await appeler(client, "PUT", chemin, fiche(), VERIFICATRICE, 409)

    async with app.state.sessions() as session:
        traces = list(await session.scalars(select(JournalAudit).order_by(JournalAudit.id)))
    assert [t.action for t in traces] == ["centre.ajoute", "centre.verifie"]
    assert traces[1].details["champs"] == ["telephone"]
    assert traces[1].adresse_ip is None


async def test_la_file_et_le_bilan(client: AsyncClient, horloge: Horloge) -> None:
    ancien = await en_ligne(client, nom="Ancien")
    horloge.avancer(days=60)
    signale = await en_ligne(client, nom="Signalé")
    assert await file(client) == []
    horloge.avancer(days=31)
    muet = await ajouter(client, nom="Muet")
    await ajouter(client, nom="Nouveau")
    await appeler(
        client, "POST", f"/centres/{signale}/signalements", {"motif": "horaires"}, attendu=204
    )
    essai = await appeler(
        client, "POST", f"/equipe/centres/{muet['id']}/sans-reponse", None, VERIFICATRICE
    )
    assert essai["essais"] == 1
    # L'erreur signalée, les jamais vérifiées (celle qui n'a pas répondu après), l'ancienne.
    assert await file(client) == ["Signalé", "Nouveau", "Muet", "Ancien"]
    bilan = await appeler(client, "GET", "/equipe/bilan", None, VERIFICATRICE)
    assert bilan == {"en_ligne": 2, "a_verifier": 4, "verifies_recemment": 1}

    verifie = await verifier(client, signale, nom="Signalé")
    assert verifie["signalements"] == []
    await verifier(client, ancien, nom="Ancien")
    assert await file(client) == ["Nouveau", "Muet"]


async def test_retirer_puis_remettre(client: AsyncClient, horloge: Horloge) -> None:
    centre_id = await en_ligne(client)
    chemin = f"/equipe/centres/{centre_id}/retrait"
    motif = {"motif": "Centre fermé"}
    await appeler(client, "POST", chemin, motif, VERIFICATRICE, 403)
    retire = await appeler(client, "POST", chemin, motif, GESTION)
    assert (retire["statut"], retire["motif_retrait"]) == ("retire", "Centre fermé")
    await appeler(client, "POST", chemin, motif, GESTION, 409)
    assert await chercher(client) == []
    assert await file(client) == []
    assert (await verifier(client, centre_id))["motif_retrait"] == ""
    assert await chercher(client) == ["CSCom d'essai"]


async def test_pas_de_doublon(client: AsyncClient) -> None:
    await ajouter(client, nom="Hôpital fictif")
    corps = fiche(nom="  HOPITAL   fictif ")
    refus = await appeler(client, "POST", "/equipe/centres", corps, VERIFICATRICE, 409)
    assert "a déjà une fiche en Commune IV" in refus["detail"]
    autre = await ajouter(client, nom="Hôpital fictif", commune="commune-5")
    chemin = f"/equipe/centres/{autre['id']}"
    await appeler(client, "PUT", chemin, corps, VERIFICATRICE, 409)


@pytest.mark.parametrize(
    "faux",
    [
        {"telephone": "12"},
        {"telephone": ""},
        {"services": []},
        {"services": ["voyance"]},
        {"commune": "commune-9"},
        {"horaires": [None] * 7},
        {"horaires": [{"ouvre": "08:00", "ferme": "08:00"}, *[None] * 6]},
        {"horaires": [{"ouvre": "8h", "ferme": "16:00"}, *[None] * 6]},
        {"latitude": 12.6},
        {"latitude": -8.0, "longitude": 12.6},  # inversées
        {"latitude": 14.49, "longitude": -4.19},  # Mopti
        {"note": 5},
    ],
)
async def test_fiches_refusees(client: AsyncClient, faux: dict[str, Any]) -> None:
    await appeler(client, "POST", "/equipe/centres", fiche(**faux), VERIFICATRICE, 422)


async def test_reserve_a_l_equipe(client: AsyncClient) -> None:
    for chemin in ("/equipe/centres", "/equipe/bilan", "/equipe/membres"):
        await appeler(client, "GET", chemin, attendu=401)
        await appeler(client, "GET", chemin, None, jeton(["marche:admin"]), 403)
    await appeler(client, "GET", "/equipe/membres", None, VERIFICATRICE, 403)


async def test_choisir_l_equipe(client: AsyncClient, comptes: Comptes) -> None:
    corps = {"telephone": "76 12 34 56", "role": "annuaire:verificateur"}
    membre = await appeler(client, "POST", "/equipe/membres", corps, GESTION, 201)
    assert [m["nom"] for m in await appeler(client, "GET", "/equipe/membres", None, GESTION)] == [
        "Dr Awa"
    ]
    await appeler(client, "DELETE", f"/equipe/membres/{membre['id']}", None, GESTION, 204)
    assert comptes.roles == [("annuaire:verificateur", False), ("annuaire:verificateur", True)]
    absent = {**corps, "telephone": "70 00 00 99"}
    await appeler(client, "POST", "/equipe/membres", absent, GESTION, 404)
    comptes.en_panne = True
    await appeler(client, "POST", "/equipe/membres", corps, GESTION, 503)
