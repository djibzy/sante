"""Un membre de la direction limité à certains espaces (un trésorier) n'ouvre que ceux-là."""

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from httpx import AsyncClient

from campagnes import acces, droits
from campagnes.referentiel import Espace

from .aides import (
    API,
    PROPRIETAIRE,
    acces_donnes,
    campagne,
    compte,
    demander,
    habiliter,
    nommer_editeur,
    ok,
)


async def _limiter(client: AsyncClient, *espaces: str, attendu: int = 200) -> Any:
    (membre,) = [m for m in await acces_donnes(client) if m["nom"] == "Issa Trésor"]
    return await ok(
        await client.patch(
            f"{API}/admin/membres/{membre['id']}",
            headers=PROPRIETAIRE,
            json={
                "role": membre["role"],
                "toutes_campagnes": membre["toutes_campagnes"],
                "campagnes": membre["campagnes"],
                "espaces": list(espaces),
            },
        ),
        attendu,
    )


async def _tresorier(client: AsyncClient, *espaces: str, toutes: bool = False) -> Any:
    ca = await campagne(client)
    entetes = compte(60, "Issa Trésor")
    portee: dict[str, Any] = {"toutes": True} if toutes else {"campagnes": [ca["reference"]]}
    await habiliter(client, entetes, "direction", nom="Issa Trésor", **portee)
    await _limiter(client, *(espaces or ("budget",)))
    return ca["reference"], entetes


def _dependances(dependant: Any) -> set[Any]:
    trouvees = {dependant.call}
    for d in dependant.dependencies:
        trouvees |= _dependances(d)
    return trouvees


def _routes(app: FastAPI) -> list[APIRoute]:
    """Les routes déclarées par chaque routeur, avec leur chemin entier."""
    return [
        r
        for inclus in app.routes
        for r in getattr(getattr(inclus, "original_router", None), "routes", [])
        if isinstance(r, APIRoute)
    ]


def test_chaque_route_a_sa_place_dans_la_table(app: FastAPI) -> None:
    """Une route nouvelle se range dans la table, sinon un membre limité se la voit refuser sans
    que personne l'ait décidé."""
    routes = {
        (methode, r.path)
        for r in _routes(app)
        if acces.contexte in _dependances(r.dependant)
        for methode in r.methods
    }
    assert len(routes) > 100
    rangees = droits.COMMUNES | droits.RESERVEES | set(droits.PAR_ESPACE)
    oubliees = [
        f"{m} {c}"
        for m, c in sorted(routes)
        if not droits.commune(m, c) and f"{m} {c.removeprefix(API)}" not in rangees
    ]
    assert oubliees == []
    connues = {f"{m} {c.removeprefix(API)}" for m, c in routes}
    assert rangees - connues == set(), "la table nomme des routes qui n'existent plus"
    assert not (droits.COMMUNES & droits.RESERVEES) and not (
        droits.RESERVEES & set(droits.PAR_ESPACE)
    )


async def test_un_tresorier_ne_voit_que_le_budget(client: AsyncClient) -> None:
    reference, entetes = await _tresorier(client)
    moi = await ok(await client.get(f"{API}/moi", headers=entetes))
    assert moi["role"] == "direction" and moi["espaces"] == ["budget"]
    base = f"{API}/campagnes/{reference}"
    assert (await ok(await client.get(f"{API}/campagnes", headers=entetes)))[0]
    await ok(await client.get(base, headers=entetes))
    await ok(await client.get(f"{base}/moyens", headers=entetes))
    ligne = {"poste": "Affiches", "categorie": "impression", "prevu": 50000}
    await ok(await client.post(f"{base}/budget", headers=entetes, json=ligne), 201)
    # Le point du jour ne lui rend que ses lignes.
    point = await ok(await client.get(f"{base}/pilotage", headers=entetes))
    assert set(point) == {"moyens"}
    # Prendre une mission reste possible, comme pour toute l'équipe.
    await ok(await client.get(f"{API}/espace-benevole", headers=entetes))
    await ok(await client.get(f"{API}/messagerie", headers=entetes))
    for chemin in (
        "contenus", "actions", "activites", "affectations", "digital", "signalements", "bilan",
        "tableau-du-jour", "fichiers", "indicateurs",
    ):  # fmt: skip
        await ok(await client.get(f"{base}/{chemin}", headers=entetes), 403)
    await ok(await client.get(f"{API}/profils", headers=entetes), 403)
    refus = await client.post(
        f"{base}/cycle", headers=entetes, json={"cycle": "pret", "revision_attendue": 1}
    )
    await ok(refus, 403)


async def test_un_membre_limite_ne_donne_aucun_acces(client: AsyncClient) -> None:
    """Même habilité sur toutes les campagnes : il s'ouvrirait le reste."""
    _, entetes = await _tresorier(client, toutes=True)
    assert (await ok(await client.get(f"{API}/moi", headers=entetes)))["gere_les_acces"] is False
    await ok(await client.get(f"{API}/admin/membres", headers=entetes), 403)
    await ok(await client.post(f"{API}/campagnes", headers=entetes, json={"nom": "Autre"}), 403)


async def test_les_cinq_espaces_font_une_direction_entiere(client: AsyncClient) -> None:
    reference, entetes = await _tresorier(client)
    membre = await _limiter(client, *(e.value for e in Espace))
    assert membre["espaces"] == []
    moi = await ok(await client.get(f"{API}/moi", headers=entetes))
    assert moi["espaces"] == [e.value for e in Espace]
    await ok(await client.get(f"{API}/campagnes/{reference}/contenus", headers=entetes))


async def test_seule_la_direction_se_limite(client: AsyncClient) -> None:
    ca = await campagne(client)
    demande = await demander(client, compte(61), "equipe", "Awa Diallo")
    reponse = await client.post(
        f"{API}/admin/demandes/{demande['id']}/decision",
        headers=PROPRIETAIRE,
        json={
            "action": "approuver",
            "revision_attendue": demande["revision"],
            "habilitation": {
                "role": "responsable_benevoles",
                "campagnes": [ca["reference"]],
                "espaces": ["budget"],
            },
        },
    )
    await ok(reponse, 422)


async def test_qui_tient_l_annuaire_garde_l_espace_benevoles(client: AsyncClient) -> None:
    await _tresorier(client, "benevoles")
    (membre,) = [m for m in await acces_donnes(client) if m["nom"] == "Issa Trésor"]
    nommer = {"membre_id": membre["id"]}
    chemin = f"{API}/admin/editeur-annuaire"
    await ok(await client.put(chemin, headers=PROPRIETAIRE, json=nommer))
    await _limiter(client, "budget", attendu=409)
    await nommer_editeur(client)
    await _limiter(client, "budget")
    await ok(await client.put(chemin, headers=PROPRIETAIRE, json=nommer), 422)


async def test_l_espace_benevoles_recrute_sans_toucher_au_cadrage(client: AsyncClient) -> None:
    reference, entetes = await _tresorier(client, "benevoles")
    base = f"{API}/campagnes/{reference}"
    fiche = await ok(await client.get(base, headers=entetes))
    corps = {"ouvert": True, "revision_attendue": fiche["revision"]}
    ouverte = await ok(await client.put(f"{base}/recrutement", headers=entetes, json=corps))
    assert ouverte["recrutement_ouvert"] is True
    await ok(await client.put(f"{base}/recrutement", headers=entetes, json=corps), 409)
    await ok(await client.patch(base, headers=entetes, json={"nom": "Autre nom"}), 403)


@pytest.mark.parametrize("espace", list(Espace))
def test_un_espace_n_ouvre_jamais_une_route_reservee(espace: Espace) -> None:
    for route in droits.RESERVEES:
        methode, chemin = route.split(" ")
        assert not droits.permise(frozenset({espace}), methode, f"{API}{chemin}")
