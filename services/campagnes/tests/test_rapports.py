"""Le rapport public d'une campagne : écrit par la direction, chiffres figés, aucune personne."""

import json

from fastapi import FastAPI
from httpx import AsyncClient

from .aides import API, JOUR, PROPRIETAIRE, benevole, campagne, journal, lancer, nommer_editeur, ok

CORPS = {
    "titre": "Ce que Parlons VIH nous a appris",
    "recit": "Trois semaines de causeries.",
    "appris": "Le soir, on vient plus.",
    "reutiliser": "Le déroulé d'une causerie de trente minutes.",
}


async def test_publier_puis_retirer(client: AsyncClient, app: FastAPI) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    url, public = f"{API}/campagnes/{ref}/rapport-public", f"{API}/rapports/{ref}"
    vide = await ok(await client.get(url, headers=PROPRIETAIRE))
    assert vide["titre"] == "Parlons VIH" and vide["revision"] is None
    # Rien à raconter avant le début.
    await ok(await client.put(url, headers=PROPRIETAIRE, json={**CORPS, "publier": True}), 409)
    await lancer(client, ca)
    evenement = {
        "espace": "sensibilisation", "genre": "webinaire", "titre": "Questions et réponses",
        "jour": JOUR, "lien": "https://meet.example.org/a", "statut": "tenu", "participants": 42,
        "rediffusion": "https://www.youtube.com/watch?v=abc",
    }  # fmt: skip
    evenements = f"{API}/campagnes/{ref}/evenements"
    await ok(await client.post(evenements, headers=PROPRIETAIRE, json=evenement), 201)

    lu = await ok(await client.put(url, headers=PROPRIETAIRE, json=CORPS))
    await ok(await client.get(public), 404)
    assert await ok(await client.get(f"{API}/rapports")) == []
    sans_recit = {**CORPS, "recit": "", "publier": True, "revision_attendue": lu["revision"]}
    await ok(await client.put(url, headers=PROPRIETAIRE, json=sans_recit), 422)
    corps = {**CORPS, "publier": True, "revision_attendue": lu["revision"]}
    lu = await ok(await client.put(url, headers=PROPRIETAIRE, json=corps))
    await ok(await client.put(url, headers=PROPRIETAIRE, json=corps), 409)

    rapport = await ok(await client.get(public))
    assert rapport["publie_le"] == JOUR and rapport["appris"] == CORPS["appris"]
    chiffres = {c["libelle"]: c["valeur"] for c in rapport["chiffres"]}
    assert chiffres == {"Événements tenus": "1", "Participations aux événements": "42"}
    assert [e["rediffusion"] for e in rapport["evenements"]] == [evenement["rediffusion"]]
    assert [r["campagne"] for r in await ok(await client.get(f"{API}/rapports"))] == [ref]
    # Ni relecteur, ni responsable, ni budget.
    assert not any(mot in json.dumps(rapport) for mot in ("Mariam", "Keïta", "budget"))

    # Un événement de plus ne change pas un rapport déjà publié.
    await ok(await client.post(evenements, headers=PROPRIETAIRE, json=evenement), 201)
    assert (await ok(await client.get(public)))["chiffres"] == rapport["chiffres"]

    corps = {**CORPS, "publier": False, "revision_attendue": lu["revision"]}
    await ok(await client.put(url, headers=PROPRIETAIRE, json=corps))
    await ok(await client.get(public), 404)
    assert {"rapport.enregistre", "rapport.publie", "rapport.depublie"} <= set(await journal(app))


async def test_un_benevole_n_ecrit_pas_le_rapport(client: AsyncClient) -> None:
    ref = (await campagne(client))["reference"]
    await nommer_editeur(client)
    awa, _ = await benevole(client, 20, [ref])
    url = f"{API}/campagnes/{ref}/rapport-public"
    await ok(await client.get(url, headers=awa), 403)
    await ok(await client.put(url, headers=awa, json=CORPS), 403)
