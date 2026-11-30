"""Le bénévole ne reçoit que sa fiche et ses missions ; le partenaire seulement ce qui est
partagé avec sa structure. Tout le reste leur est refusé par le serveur."""

from datetime import date
from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import update

from campagnes.models import Campagne, Profil

from .aides import (
    API,
    JOUR,
    PROPRIETAIRE,
    activite,
    benevole,
    campagne,
    compte,
    habiliter,
    journal,
    nommer_editeur,
    ok,
)

INTERDITS = (
    "/campagnes",
    "/campagnes/CA-101",
    "/campagnes/CA-101/activites",
    "/campagnes/CA-101/affectations",
    "/campagnes/CA-101/contenus",
    "/campagnes/CA-101/digital",
    "/campagnes/CA-101/digital/releves",
    "/campagnes/CA-101/bilan",
    "/campagnes/CA-101/bilan.csv",
    "/profils",
    "/structures",
    "/admin/membres",
    "/admin/demandes",
    "/admin/editeur-annuaire",
)


async def _confier(
    client: AsyncClient,
    reference: str,
    fiche: dict[str, Any],
    seance: dict[str, Any],
    **autres: Any,
) -> dict[str, Any]:
    corps = {
        "profil_id": fiche["id"],
        "activite_id": seance["id"],
        "titre": "Accueil des participants",
        "jour": JOUR,
        "heure_debut": "08:30",
        "heure_fin": "11:30",
        "referent": "Mariam",
        **autres,
    }
    resultat: dict[str, Any] = await ok(
        await client.post(
            f"{API}/campagnes/{reference}/affectations", json=corps, headers=PROPRIETAIRE
        ),
        201,
    )
    return resultat


async def _repondre(
    client: AsyncClient, entetes: dict[str, str], mission: dict[str, Any], reponse: str
) -> Any:
    return await client.post(
        f"{API}/espace-benevole/missions/{mission['id']}/reponse",
        json={"reponse": reponse, "revision_attendue": mission["revision"]},
        headers=entetes,
    )


async def test_le_benevole_ne_voit_que_le_sien(client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await campagne(client)
    seance = await activite(client, ca["reference"])
    awa, fiche_awa = await benevole(client, 10, [ca["reference"]])
    binta, fiche_binta = await benevole(client, 11, [ca["reference"]], prenom="Binta", nom="Koné")
    a_awa = await _confier(client, ca["reference"], fiche_awa, seance)
    a_binta = await _confier(client, ca["reference"], fiche_binta, seance, titre="Animation")

    espace = await ok(await client.get(f"{API}/espace-benevole", headers=awa))
    assert espace["profil"]["prenom"] == "Awa" and "id" not in espace["profil"]
    assert [m["id"] for m in espace["missions"]] == [a_awa["id"]]
    mission = espace["missions"][0]
    assert mission["lieu"] == "Lycée de Lafiabougou" and mission["peut_repondre"]
    assert "Binta" not in str(espace) and "profil_id" not in str(espace)

    # Rien d'interne : ni annuaire, ni cadrage, ni missions des autres, ni accès.
    for chemin in INTERDITS:
        assert (await client.get(f"{API}{chemin}", headers=awa)).status_code == 403, chemin
    assert (await client.get(f"{API}/espace-partenaire", headers=awa)).status_code == 403
    intrusion = await _repondre(client, awa, a_binta, "accepter")
    assert intrusion.status_code == 404
    ecriture = await client.patch(
        f"{API}/affectations/{a_awa['id']}",
        json={"profil_id": fiche_awa["id"], "activite_id": seance["id"], "titre": "Autre",
              "referent": "Moi", "revision_attendue": 1},
        headers=awa,
    )  # fmt: skip
    assert ecriture.status_code == 403
    assert [
        m["titre"]
        for m in (await ok(await client.get(f"{API}/espace-benevole", headers=binta)))["missions"]
    ] == ["Animation"]


async def test_la_reponse_du_benevole(app: FastAPI, client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await campagne(client)
    seance = await activite(client, ca["reference"])
    awa, fiche = await benevole(client, 10, [ca["reference"]])
    datee = await _confier(client, ca["reference"], fiche, seance)
    sans_date = await _confier(
        client, ca["reference"], fiche, seance, jour=None, heure_debut=None, heure_fin=None
    )

    pas_datee = await _repondre(client, awa, sans_date, "accepter")
    assert pas_datee.status_code == 409 and "dater" in pas_datee.json()["detail"]
    perimee = await _repondre(client, awa, {**datee, "revision": 7}, "accepter")
    assert perimee.status_code == 409 and perimee.json()["detail"]["code"] == "conflit"

    acceptee = await ok(await _repondre(client, awa, datee, "accepter"))
    assert acceptee["statut"] == "acceptee" and acceptee["reponse"] == "acceptee"
    # Répéter la même réponse ne change rien, même avec une ancienne révision.
    encore = await ok(await _repondre(client, awa, datee, "accepter"))
    assert encore["revision"] == acceptee["revision"]

    # Le référent change l'horaire : la confirmation repart de zéro.
    corps = {
        "profil_id": fiche["id"],
        "activite_id": seance["id"],
        "titre": datee["titre"],
        "jour": JOUR,
        "heure_debut": "14:00",
        "heure_fin": "16:00",
        "referent": "Mariam",
        "statut": "acceptee",
        "revision_attendue": acceptee["revision"],
    }
    deplacee = await ok(
        await client.patch(f"{API}/affectations/{datee['id']}", json=corps, headers=PROPRIETAIRE)
    )
    assert deplacee["reponse"] == "" and deplacee["repondu_le"] is None

    declinee = await ok(await _repondre(client, awa, deplacee, "decliner"))
    assert declinee["statut"] == "annulee" and not declinee["peut_repondre"]
    trop_tard = await _repondre(client, awa, declinee, "accepter")
    assert trop_tard.status_code == 409
    assert (await journal(app)).count("affectation.reponse") == 2


async def test_fiche_non_approuvee_campagne_fermee_conservation_finie(
    app: FastAPI, client: AsyncClient
) -> None:
    await nommer_editeur(client)
    ca = await campagne(client)
    seance = await activite(client, ca["reference"])
    awa, fiche = await benevole(client, 10, [ca["reference"]])
    mission = await _confier(client, ca["reference"], fiche, seance)

    # Passé la fin de conservation (fin de campagne + 30 jours), plus rien de nominatif ne s'écrit.
    async with app.state.sessions() as session:
        await session.execute(
            update(Campagne).values(debut_le=date(2026, 10, 1), fin_le=date(2026, 10, 31))
        )
        await session.commit()
    finie = await _repondre(client, awa, mission, "accepter")
    assert finie.status_code == 403 and "conservation" in finie.json()["detail"]
    nouvelle = await client.post(
        f"{API}/campagnes/{ca['reference']}/affectations",
        json={
            "profil_id": fiche["id"],
            "activite_id": seance["id"],
            "titre": "Tard",
            "referent": "Mariam",
        },
        headers=PROPRIETAIRE,
    )
    assert nouvelle.status_code == 403

    async with app.state.sessions() as session:
        await session.execute(update(Profil).values(statut_demande="en_attente"))
        await session.commit()
    attente = await client.get(f"{API}/espace-benevole", headers=awa)
    assert attente.status_code == 403 and "approuvée" in attente.json()["detail"]


async def test_le_partenaire_ne_voit_que_ce_qui_est_partage(client: AsyncClient) -> None:
    await nommer_editeur(client)
    structure = await ok(
        await client.post(
            f"{API}/structures", json={"nom": "Fondation Santé"}, headers=PROPRIETAIRE
        ),
        201,
    )
    partagee = await campagne(
        client, portail_partenaire=True, objectif_partenaire="Soutenir six causeries"
    )
    fermee = await campagne(client, nom="Campagne non partagée")
    autre = await campagne(client, nom="Campagne d'un autre partenaire", portail_partenaire=True)
    await activite(
        client, partagee["reference"], titre="Causerie publique", partage_partenaire=True
    )
    await activite(client, partagee["reference"], titre="Réunion interne", responsable="Mariam")
    await activite(client, autre["reference"], titre="Ailleurs", partage_partenaire=True)
    _, fiche = await benevole(client, 10, [partagee["reference"]])
    fondation = compte(20, "Fondation")
    await habiliter(
        client,
        fondation,
        "partenaire",
        campagnes=[partagee["reference"], fermee["reference"]],
        structure_id=structure["id"],
    )

    espace = await ok(await client.get(f"{API}/espace-partenaire", headers=fondation))
    assert espace["structure"] == "Fondation Santé"
    assert [c["nom"] for c in espace["campagnes"]] == ["Parlons VIH"]  # portail fermé : absente
    vue = espace["campagnes"][0]
    assert vue["objectif_partenaire"] == "Soutenir six causeries"
    assert [a["titre"] for a in vue["activites"]] == ["Causerie publique"]
    texte = str(espace)
    for interdit in ("Mariam", "Diallo", "Réunion interne", "Ailleurs", fiche["id"], "preuve"):
        assert interdit not in texte, interdit
    # Aucune route interne, ni l'espace d'un bénévole.
    for chemin in (*INTERDITS, "/espace-benevole", "/espace-benevole/digital"):
        assert (await client.get(f"{API}{chemin}", headers=fondation)).status_code == 403, chemin
