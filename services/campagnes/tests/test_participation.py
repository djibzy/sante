"""Prendre soi-même une mission de terrain : l'équipe donne un nombre de places, le bénévole
s'inscrit d'un geste."""

from typing import Any

from httpx import AsyncClient

from .aides import API, PROPRIETAIRE, activite, benevole, campagne, lancer, nommer_editeur, ok

ESPACE = f"{API}/espace-benevole"


async def _prendre(client: AsyncClient, qui: dict[str, str], seance: dict[str, Any]) -> Any:
    return await client.post(f"{ESPACE}/activites/{seance['id']}/participation", headers=qui)


async def _a_prendre(client: AsyncClient, qui: dict[str, str]) -> list[dict[str, Any]]:
    espace = await ok(await client.get(ESPACE, headers=qui))
    resultat: list[dict[str, Any]] = espace["a_prendre"]
    return resultat


async def _decor(client: AsyncClient) -> tuple[str, dict[str, Any]]:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    seance = await activite(
        client, ca["reference"], titre="Stand au marché", jour="2026-12-05", places=1
    )
    return ca["reference"], seance


async def test_le_benevole_prend_une_mission(client: AsyncClient) -> None:
    reference, seance = await _decor(client)
    awa, _ = await benevole(client, 70, [reference], telephone="76 00 00 70")
    # Seule l'activité qui a des places se propose : celle que l'équipe confie n'y est pas.
    (proposee,) = await _a_prendre(client, awa)
    assert (proposee["titre"], proposee["libres"]) == ("Stand au marché", 1)
    assert "prevu" not in proposee and "preuve" not in proposee

    mission = await ok(await _prendre(client, awa, seance), 201)
    assert mission["statut"] == "acceptee" and mission["reponse"] == "acceptee"
    # Un second appui rend la même mission.
    assert (await ok(await _prendre(client, awa, seance), 201))["id"] == mission["id"]
    assert await _a_prendre(client, awa) == []
    espace = await ok(await client.get(ESPACE, headers=awa))
    assert [m["titre"] for m in espace["missions"]] == ["Stand au marché"]
    # L'équipe la voit comme une mission confiée.
    vues = await ok(
        await client.get(f"{API}/campagnes/{reference}/affectations", headers=PROPRIETAIRE)
    )
    assert [a["id"] for a in vues["affectations"]] == [mission["id"]]


async def test_la_derniere_place_puis_une_place_rendue(client: AsyncClient) -> None:
    reference, seance = await _decor(client)
    awa, _ = await benevole(client, 70, [reference], telephone="76 00 00 70")
    issa, _ = await benevole(client, 71, [reference], prenom="Issa", telephone="76 00 00 71")
    mission = await ok(await _prendre(client, awa, seance), 201)
    assert await _a_prendre(client, issa) == []
    await ok(await _prendre(client, issa, seance), 409)
    await ok(
        await client.post(
            f"{ESPACE}/missions/{mission['id']}/reponse",
            headers=awa,
            json={"reponse": "decliner", "revision_attendue": mission["revision"]},
        )
    )
    assert len(await _a_prendre(client, issa)) == 1
    await ok(await _prendre(client, issa, seance), 201)


async def test_ce_qui_ne_se_prend_pas(client: AsyncClient) -> None:
    reference, seance = await _decor(client)
    awa, _ = await benevole(client, 70, [reference], telephone="76 00 00 70")
    autre = await campagne(client, nom="Une autre")
    sans_places = await activite(client, reference, jour="2026-12-06")
    ailleurs = await activite(client, autre["reference"], places=5)
    passee = await activite(client, reference, jour="2026-11-30", places=5)
    await ok(await _prendre(client, awa, sans_places), 404)
    await ok(await _prendre(client, awa, ailleurs), 404)
    await ok(await _prendre(client, awa, passee), 409)
    ca = await ok(await client.get(f"{API}/campagnes/{reference}", headers=PROPRIETAIRE))
    await ok(
        await client.post(
            f"{API}/campagnes/{reference}/cycle",
            headers=PROPRIETAIRE,
            json={"cycle": "en_pause", "revision_attendue": ca["revision"]},
        )
    )
    assert await _a_prendre(client, awa) == []
    await ok(await _prendre(client, awa, seance), 409)
