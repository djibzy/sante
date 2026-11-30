"""L'annuaire à huit champs et son éditeur unique, le périmètre du responsable, les missions de
terrain sans texte libre, les plafonds à coût constant."""

from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import select, text

from campagnes.models import Profil

from .aides import (
    API,
    JOUR,
    PROPRIETAIRE,
    activite,
    campagne,
    compte,
    habiliter,
    journal,
    nommer_editeur,
    ok,
    profil,
)

CHAMPS = {
    "id", "prenom", "nom", "telephone", "zone", "equipe", "disponibilites", "role",
    "statut_demande", "libelle_statut", "revision",
}  # fmt: skip


def _mission(fiche: dict[str, Any], seance: dict[str, Any], **autres: Any) -> dict[str, Any]:
    return {
        "profil_id": fiche["id"],
        "activite_id": seance["id"],
        "titre": "Accueil des participants",
        "jour": JOUR,
        "heure_debut": "08:30",
        "heure_fin": "11:30",
        "referent": "Mariam",
        **autres,
    }


async def test_une_fiche_a_huit_champs(app: FastAPI, client: AsyncClient) -> None:
    await nommer_editeur(client)
    fiche = await profil(client)
    assert set(fiche) == CHAMPS and fiche["telephone"] == "+22376123456"
    refus = [
        {"prenom": "Awa", "nom": "Diallo", "note": "suit un traitement"},
        {"prenom": "Awa", "nom": "Diallo", "statut_vih": "x"},
        {"prenom": "", "nom": "Diallo"},
        {"prenom": "Awa", "nom": "Diallo", "telephone": "12"},
        {"prenom": "Awa", "nom": "Diallo", "disponibilites": ["matin", "matin"]},
        {"prenom": "Awa", "nom": "Diallo", "disponibilites": ["indisponible", "soir"]},
        {"prenom": "Awa", "nom": "Diallo", "disponibilites": ["la nuit"]},
        {"prenom": "Awa", "nom": "Diallo", "zone": "x" * 101},
    ]
    for corps in refus:
        reponse = await client.post(f"{API}/profils", json=corps, headers=PROPRIETAIRE)
        assert reponse.status_code == 422, corps

    correction = {
        "prenom": "Awa",
        "nom": "Diallo Traoré",
        "telephone": "",
        "disponibilites": ["indisponible"],
        "statut_demande": "approuvee",
        "revision_attendue": fiche["revision"],
    }
    corrigee = await ok(
        await client.patch(f"{API}/profils/{fiche['id']}", json=correction, headers=PROPRIETAIRE)
    )
    assert corrigee["nom"] == "Diallo Traoré" and corrigee["telephone"] == ""
    assert corrigee["revision"] == 2
    perimee = await client.patch(
        f"{API}/profils/{fiche['id']}", json=correction, headers=PROPRIETAIRE
    )
    assert perimee.status_code == 409 and perimee.json()["detail"]["code"] == "conflit"
    # Le journal dit qui a touché quelle fiche, jamais son contenu.
    async with app.state.sessions() as session:
        details = (await session.execute(text("SELECT details::text FROM journal_audit"))).scalars()
        assert not any("Diallo" in d or "76123456" in d for d in details)
    assert (await journal(app)).count("profil.modifie") == 1


async def test_l_annuaire_se_lit_page_par_page(app: FastAPI, client: AsyncClient) -> None:
    await nommer_editeur(client)
    for numero in range(7):
        await profil(
            client, prenom=f"Awa{numero}", nom="Koné", zone="Kalaban" if numero else "Sébénikoro"
        )
    await profil(client, prenom="100%", nom="Joker_", statut_demande="en_attente")

    page = await ok(await client.get(f"{API}/profils?limite=3", headers=PROPRIETAIRE))
    assert len(page["profils"]) == 3 and page["total"] == 8 and page["editeur"] is True
    vus = [p["id"] for p in page["profils"]]
    while page["suivant"]:
        page = await ok(
            await client.get(
                f"{API}/profils?limite=3&apres={page['suivant']}", headers=PROPRIETAIRE
            )
        )
        vus += [p["id"] for p in page["profils"]]
    assert len(vus) == len(set(vus)) == 8
    assert (await client.get(f"{API}/profils?limite=500", headers=PROPRIETAIRE)).status_code == 422

    async def chercher(requete: str) -> list[str]:
        resultat = await ok(await client.get(f"{API}/profils?{requete}", headers=PROPRIETAIRE))
        return [p["prenom"] for p in resultat["profils"]]

    assert await chercher("q=awa3") == ["Awa3"]
    assert await chercher("q=sébéni") == ["Awa0"]
    assert await chercher("q=%25") == ["100%"]  # « % » est cherché tel quel, pas comme joker
    assert await chercher("q=_") == ["100%"]
    assert await chercher("statut=en_attente") == ["100%"]

    app.state.parametres.profils_max = 8
    pleine = await client.post(
        f"{API}/profils", json={"prenom": "Un", "nom": "De trop"}, headers=PROPRIETAIRE
    )
    assert pleine.status_code == 409
    async with app.state.sessions() as session:
        assert len(list(await session.scalars(select(Profil.id)))) == 8  # le compteur dit vrai


async def test_le_responsable_ne_voit_que_son_perimetre(client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca, autre = await campagne(client), await campagne(client, nom="Autre campagne")
    mariam = compte(2, "Mariam")
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[ca["reference"]])
    dans, hors, libre = (
        await profil(client, prenom="Dans"),
        await profil(client, prenom="Hors"),
        await profil(client, prenom="Libre"),
    )
    seance, ailleurs = (
        await activite(client, ca["reference"]),
        await activite(client, autre["reference"]),
    )
    for fiche, reference, lieu in (
        (dans, ca["reference"], seance),
        (hors, autre["reference"], ailleurs),
    ):
        await ok(
            await client.post(
                f"{API}/campagnes/{reference}/affectations",
                json=_mission(fiche, lieu),
                headers=PROPRIETAIRE,
            ),
            201,
        )
    visibles = await ok(await client.get(f"{API}/profils", headers=mariam))
    assert [p["prenom"] for p in visibles["profils"]] == ["Dans"]
    assert visibles["total"] is None and visibles["editeur"] is False
    assert (await client.get(f"{API}/profils/{hors['id']}", headers=mariam)).status_code == 404
    assert (await client.get(f"{API}/profils/{libre['id']}", headers=mariam)).status_code == 404
    assert (await client.get(f"{API}/profils/{dans['id']}", headers=mariam)).status_code == 200
    # Elle lit sa campagne, pas l'autre ; et elle n'écrit pas dans l'annuaire.
    missions = f"{API}/campagnes/{autre['reference']}/affectations"
    assert (await client.get(missions, headers=mariam)).status_code == 404
    modif = {"prenom": "Dans", "nom": "Diallo", "revision_attendue": dans["revision"]}
    assert (
        await client.patch(f"{API}/profils/{dans['id']}", json=modif, headers=mariam)
    ).status_code == 403


async def test_missions_de_terrain(app: FastAPI, client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca, autre = await campagne(client), await campagne(client, nom="Autre campagne")
    seance, ailleurs = (
        await activite(client, ca["reference"]),
        await activite(client, autre["reference"]),
    )
    fiche = await profil(client)
    attente = await profil(client, prenom="Binta", statut_demande="en_attente")
    url = f"{API}/campagnes/{ca['reference']}/affectations"
    refus = [
        _mission(fiche, seance, note="Arrive en retard"),  # aucun texte libre
        _mission(fiche, seance, heure_fin=None),
        _mission(fiche, seance, heure_debut="12:00", heure_fin="09:00"),
        _mission(fiche, seance, jour=None),
        _mission(fiche, seance, jour=None, heure_debut=None, heure_fin=None, statut="acceptee"),
        _mission(fiche, seance, statut="realisee"),  # réalisée sans présence
        _mission(fiche, seance, presence="absent", heures=2),
        _mission(fiche, seance, heures=30),
        _mission(attente, seance),  # fiche pas encore approuvée
        _mission(fiche, ailleurs),  # activité d'une autre campagne
        _mission(fiche, seance, referent=""),
    ]
    for corps in refus:
        reponse = await client.post(url, json=corps, headers=PROPRIETAIRE)
        assert reponse.status_code == 422, corps

    mission = await ok(
        await client.post(url, json=_mission(fiche, seance), headers=PROPRIETAIRE), 201
    )
    assert mission["statut"] == "proposee" and mission["genre"] == "physique"
    liste = await ok(await client.get(f"{url}?q=diallo&jour={JOUR}", headers=PROPRIETAIRE))
    assert [m["benevole"] for m in liste["affectations"]] == ["Awa Diallo"]
    assert (await ok(await client.get(f"{url}?q=personne", headers=PROPRIETAIRE)))[
        "affectations"
    ] == []

    realisee = _mission(
        fiche, seance, statut="realisee", presence="present", heures=3,
        revision_attendue=mission["revision"],
    )  # fmt: skip
    faite = await ok(
        await client.patch(
            f"{API}/affectations/{mission['id']}", json=realisee, headers=PROPRIETAIRE
        )
    )
    assert faite["heures"] == 3.0 and faite["libelle_presence"] == "Présent"
    perimee = await client.patch(
        f"{API}/affectations/{mission['id']}", json=realisee, headers=PROPRIETAIRE
    )
    assert perimee.status_code == 409
    annuler = f"{API}/affectations/{mission['id']}/annulation"
    deja_faite = await client.post(
        annuler, json={"revision_attendue": faite["revision"]}, headers=PROPRIETAIRE
    )
    assert deja_faite.status_code == 409

    seconde = await ok(
        await client.post(url, json=_mission(fiche, seance), headers=PROPRIETAIRE), 201
    )
    annulee = await ok(
        await client.post(
            f"{API}/affectations/{seconde['id']}/annulation",
            json={"revision_attendue": seconde["revision"]},
            headers=PROPRIETAIRE,
        )
    )
    assert annulee["statut"] == "annulee"

    app.state.parametres.affectations_max = 2
    pleine = await client.post(url, json=_mission(fiche, seance), headers=PROPRIETAIRE)
    assert pleine.status_code == 409 and "maximal" in pleine.json()["detail"]
    assert {"affectation.creee", "affectation.modifiee", "affectation.annulee"} <= set(
        await journal(app)
    )
