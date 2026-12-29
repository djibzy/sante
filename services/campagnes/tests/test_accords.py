"""Espace de gestion : les missions qui attendent, et la réponse du propriétaire."""

from uuid import UUID

from fastapi import FastAPI
from httpx import AsyncClient

from .aides import (
    API,
    JOUR,
    PROPRIETAIRE,
    campagne,
    habiliter,
    journal,
    lancer,
    nommer_editeur,
    numero_de,
    ok,
)
from .conftest import jeton
from .test_publier import _publier

FATOU = jeton([], "Fatou Traoré", UUID(int=20), numero_de(20), publie=[])
FATOU_SEULE = jeton([], "Fatou Traoré", UUID(int=20), numero_de(20), publie=["campagnes:mission"])


async def test_la_direction_attend_par_defaut(app: FastAPI, client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    await habiliter(client, FATOU, "direction", campagnes=[ref], nom="Fatou Traoré")
    assert await ok(await client.get(f"{API}/accords/equipe", headers=PROPRIETAIRE)) == [
        {"compte_id": str(UUID(int=20)), "nom": "Fatou Traoré"}
    ]

    mission = await ok(await _publier(client, ref, FATOU), 201)
    assert mission["statut"] == "a_valider"
    lu = await ok(await client.get(f"{API}/accords", headers=PROPRIETAIRE))
    (demande,) = lu["a_approuver"]
    assert (demande["id"], demande["auteur_id"]) == (mission["id"], str(UUID(int=20)))
    assert "Texte à publier" in [ligne["nom"] for ligne in demande["lignes"]]
    assert len(await ok(await client.get(f"{API}/accords/miennes", headers=FATOU))) == 1

    url = f"{API}/accords/{mission['id']}/decision"
    accord = {"accepte": True, "version": demande["version"]}
    assert (await client.get(f"{API}/accords", headers=FATOU)).status_code == 403
    assert (await client.post(url, json=accord, headers=FATOU)).status_code == 403
    assert (await client.post(url, json={"accepte": True}, headers=PROPRIETAIRE)).status_code == 409
    sans_motif = await client.post(url, json={"accepte": False}, headers=PROPRIETAIRE)
    assert sans_motif.status_code == 422
    await ok(await client.post(url, json=accord, headers=PROPRIETAIRE))
    plans = await ok(await client.get(f"{API}/accords", headers=PROPRIETAIRE))
    assert plans["a_approuver"] == []
    assert "digital.mission_validee" in await journal(app)

    # Avec le droit donné dans l'espace de gestion, elle publie seule.
    seule = await ok(await _publier(client, ref, FATOU_SEULE, titre="Les centres ouverts"), 201)
    assert (seule["statut"], seule["jour"]) == ("publie", JOUR)


async def test_renvoyer_avec_un_motif(client: AsyncClient) -> None:
    await nommer_editeur(client)
    ref = (await lancer(client, await campagne(client)))["reference"]
    await habiliter(client, FATOU, "direction", campagnes=[ref], nom="Fatou Traoré")
    mission = await ok(await _publier(client, ref, FATOU), 201)
    renvoi = {"accepte": False, "motif": "Le texte est trop long"}
    url = f"{API}/accords/{mission['id']}/decision"
    vue = await ok(await client.post(url, json=renvoi, headers=PROPRIETAIRE))
    assert (vue["etat"], vue["motif"]) == ("renvoyee", "Le texte est trop long")
    lu = await ok(await client.get(f"{API}/accords", headers=PROPRIETAIRE))
    assert [b["id"] for b in lu["brouillons"]] == [mission["id"]]
