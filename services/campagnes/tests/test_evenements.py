"""Webinaires, exposés et lives : ce que tout le monde lit, l'inscription avec un simple compte,
et ce que l'outil garde d'une personne inscrite."""

from datetime import timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import func, select

from campagnes import horloge
from campagnes.conservation import conserver
from campagnes.models import InscriptionEvenement

from .aides import API, PROPRIETAIRE, campagne, compte, habiliter, journal, lancer, ok
from .conftest import MIDI

EXPOSE = {
    "espace": "formation",
    "genre": "expose",
    "titre": "Parler du dépistage sans juger",
    "intervenant": "Dr Keïta",
    "partenaires": "Association Jigiya",
    "jour": "2026-12-05",
    "heure_debut": "16:00",
    "heure_fin": "17:00",
    "lieu": "Maison des jeunes",
    "lien": "https://meet.example.org/expose",
    "statut": "annonce",
}


async def _creer(client: AsyncClient, ref: str, attendu: int = 201, **autres: Any) -> Any:
    url = f"{API}/campagnes/{ref}/evenements"
    corps = {**EXPOSE, **autres}
    return await ok(await client.post(url, headers=PROPRIETAIRE, json=corps), attendu)


async def _modifier(client: AsyncClient, e: Any, attendu: int = 200, **autres: Any) -> Any:
    corps = {**EXPOSE, "revision_attendue": e["revision"], **autres}
    url = f"{API}/evenements/{e['id']}"
    return await ok(await client.patch(url, headers=PROPRIETAIRE, json=corps), attendu)


async def _programme(client: AsyncClient) -> list[dict[str, Any]]:
    lu: list[dict[str, Any]] = (await ok(await client.get(f"{API}/evenements")))["evenements"]
    return lu


def _inscription(evenement: Any) -> str:
    return f"{API}/moi/evenements/{evenement['id']}/inscription"


async def test_un_evenement_suit_le_cadrage_de_sa_campagne(client: AsyncClient) -> None:
    ca = await campagne(client)
    # Tant que la campagne n'est pas prête, on prépare sans annoncer.
    await _creer(client, ca["reference"], 409)
    brouillon = await _creer(client, ca["reference"], statut="brouillon")
    assert await _programme(client) == []
    await ok(await client.post(_inscription(brouillon), headers=compte(30)), 404)

    await lancer(client, ca)
    assert await _programme(client) == []
    annonce = await _modifier(client, brouillon)
    await _modifier(client, brouillon, 409)  # une version dépassée
    (lu,) = await _programme(client)
    assert lu["titre"] == EXPOSE["titre"] and lu["etat"] == "ouvert"
    assert (lu["libelle_espace"], lu["libelle_genre"]) == ("Formation", "Exposé")
    # Le lien pour rejoindre se donne à l'inscription ; rien de la gestion ne sort.
    assert lu["lien"] == "" and not {"inscrits", "revision", "participants"} & set(lu)
    await _modifier(client, annonce, 422, heure_fin="15:00")
    await _modifier(client, annonce, 422, lien="http://exemple.org")
    await _modifier(client, annonce, 422, lien="", lieu="")
    await _modifier(client, annonce, 422, statut="tenu")  # il n'a pas encore eu lieu


async def test_un_compte_suffit_pour_s_inscrire(client: AsyncClient, app: FastAPI) -> None:
    ca = await campagne(client)
    await lancer(client, ca)
    expose = await _creer(client, ca["reference"], places=1)
    awa, binta = compte(30, "Awa Diallo"), compte(31, "Binta Traoré")
    await ok(await client.post(_inscription(expose)), 401)
    for _ in range(2):  # deux fois ne compte qu'une
        inscrite = await ok(await client.post(_inscription(expose), headers=awa))
        assert inscrite["inscrit"] and inscrite["lien"] == EXPOSE["lien"]
        assert inscrite["libres"] == 0
    await ok(await client.post(_inscription(expose), headers=binta), 409)
    (sien,) = await ok(await client.get(f"{API}/moi/evenements", headers=awa))
    assert sien["lien"] == EXPOSE["lien"]
    assert await ok(await client.get(f"{API}/moi/evenements", headers=binta)) == []

    noms = f"{API}/evenements/{expose['id']}/inscrits"
    assert await ok(await client.get(noms, headers=PROPRIETAIRE)) == ["Awa Diallo"]
    await ok(await client.get(noms, headers=awa), 403)
    # Avec des inscrits, on annule ; on ne supprime pas.
    url = f"{API}/evenements/{expose['id']}"
    await ok(await client.delete(url, headers=PROPRIETAIRE), 409)
    assert (await client.delete(_inscription(expose), headers=awa)).status_code == 204
    await ok(await client.post(_inscription(expose), headers=binta))
    await _modifier(client, expose, statut="annule")
    (annule,) = await ok(await client.get(f"{API}/moi/evenements", headers=binta))
    assert annule["etat"] == "annule" and annule["lien"] == ""
    await ok(await client.post(_inscription(expose), headers=awa), 409)
    assert {"evenement.inscription", "evenement.desinscription"} <= set(await journal(app))


async def test_le_lien_d_un_live_est_public(client: AsyncClient) -> None:
    ca = await campagne(client)
    await lancer(client, ca)
    lien = "https://www.facebook.com/yasal/live"
    await _creer(client, ca["reference"], genre="live", espace="sensibilisation", lien=lien)
    assert [e["lien"] for e in await _programme(client)] == [lien]


async def test_apres_l_evenement(
    client: AsyncClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    ca = await campagne(client)
    await lancer(client, ca)
    expose = await _creer(client, ca["reference"])
    awa = compte(30, "Awa Diallo")
    await ok(await client.post(_inscription(expose), headers=awa))
    donnees = await ok(await client.get(f"{API}/moi/donnees", headers=awa))
    assert [e["titre"] for e in donnees["evenements"]] == [EXPOSE["titre"]]

    monkeypatch.setattr(horloge, "maintenant", lambda: MIDI + timedelta(days=5))
    assert (await _programme(client))[0]["etat"] == "passe"
    await ok(await client.post(_inscription(expose), headers=compte(31)), 409)
    suite = {"statut": "tenu", "compte_rendu": "Beaucoup de questions."}
    await _modifier(client, expose, 422, **suite, participants=3)
    tenu = await _modifier(client, expose, **suite, participants="moins de 5")
    assert tenu["participants"] == "moins de 5"
    (lu,) = await _programme(client)
    assert lu["compte_rendu"] == "Beaucoup de questions." and "participants" not in lu

    # Trente jours après, le nom s'efface ; l'événement reste.
    async def inscrits() -> int | None:
        await conserver(app.state.sessions, app.state.parametres)
        async with app.state.sessions() as session:
            return await session.scalar(select(func.count()).select_from(InscriptionEvenement))

    monkeypatch.setattr(horloge, "maintenant", lambda: MIDI + timedelta(days=34))
    assert await inscrits() == 1
    monkeypatch.setattr(horloge, "maintenant", lambda: MIDI + timedelta(days=35))
    assert await inscrits() == 0
    assert len(await _programme(client)) == 1


async def test_effacer_son_compte_efface_ses_inscriptions(client: AsyncClient) -> None:
    ca = await campagne(client)
    await lancer(client, ca)
    expose = await _creer(client, ca["reference"])
    awa = compte(30, "Awa Diallo")
    await ok(await client.post(_inscription(expose), headers=awa))
    etat = await ok(await client.get(f"{API}/moi/oubli", headers=awa))
    assert etat["garde"]["evenements"] == 1
    assert (await client.post(f"{API}/moi/oubli", headers=awa)).status_code == 204
    noms = f"{API}/evenements/{expose['id']}/inscrits"
    assert await ok(await client.get(noms, headers=PROPRIETAIRE)) == []


async def test_la_direction_ne_voit_que_ses_campagnes(client: AsyncClient) -> None:
    sienne, autre = await campagne(client), await campagne(client, nom="Autre")
    evenement = await _creer(client, autre["reference"], statut="brouillon")
    dir_ = compte(40, "Oumar")
    await habiliter(client, dir_, "direction", campagnes=[sienne["reference"]])
    url = f"{API}/campagnes/{sienne['reference']}/evenements"
    assert await ok(await client.get(url, headers=dir_)) == []
    url = f"{API}/campagnes/{autre['reference']}/evenements"
    await ok(await client.get(url, headers=dir_), 404)
    await ok(await client.get(f"{API}/evenements/{evenement['id']}/inscrits", headers=dir_), 404)
    await ok(await client.delete(f"{API}/evenements/{evenement['id']}", headers=dir_), 404)
    corps = {**EXPOSE, "statut": "brouillon"}
    await ok(
        await client.patch(f"{API}/evenements/{evenement['id']}", headers=dir_, json=corps), 404
    )
