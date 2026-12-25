"""« Mon compte » : la personne efface elle-même ce que Campagnes garde sur elle. Ses missions
passées restent comme des lignes sans nom ; les totaux de la campagne ne bougent pas."""

from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import text

from campagnes import capacite

from .aides import (
    API,
    JOUR,
    PROPRIETAIRE,
    acces_donnes,
    activite,
    benevole,
    campagne,
    compte,
    contenu_valide,
    demander,
    habiliter,
    journal,
    lancer,
    mission,
    nommer_editeur,
    offre,
    ok,
    plan,
)

OUBLI = f"{API}/moi/oubli"
ESPACE = f"{API}/espace-benevole/digital"


async def test_un_benevole_efface_ses_donnees(app: FastAPI, client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    awa, fiche = await benevole(client, 20, [ref])
    seances: list[dict[str, Any]] = await ok(
        await client.get(f"{API}/campagnes/{ref}/activites", headers=PROPRIETAIRE)
    )
    await mission(client, ref, fiche, seances[0], statut="realisee", presence="present", heures=3)
    a_venir = await activite(client, ref, titre="Stand au marché", jour="2026-12-05")
    await mission(client, ref, fiche, a_venir)
    contenu = await contenu_valide(client, ref)
    du_jour = await plan(client, ref, [offre(contenu)])
    choix = {"plan_id": du_jour["id"], "offres": [du_jour["offres"][0]["id"]]}
    (publication,) = (await ok(await client.post(f"{ESPACE}/choix", json=choix, headers=awa), 201))[
        "missions"
    ]
    releve = await ok(
        await client.post(
            f"{ESPACE}/releves",
            headers=awa,
            json={
                "affectation_id": publication,
                "publie_le": f"{JOUR}T08:00:00Z",
                "observe_le": f"{JOUR}T10:00:00Z",
                "lien_publication": "https://www.facebook.com/awa/posts/1",
                "mesures": {"vues": 120},
                "revision_attendue": 0,
            },
        )
    )
    await ok(
        await client.post(
            f"{API}/releves-digitaux/{releve['id']}/revue",
            headers=PROPRIETAIRE,
            json={
                "decision": "relu",
                "motif": "declaration_confirmee",
                "revision_attendue": releve["revision"],
            },
        )
    )
    bilan_avant = await ok(await client.get(f"{API}/campagnes/{ref}/bilan", headers=PROPRIETAIRE))

    # Avant de décider, Awa peut lire tout ce que l'outil garde sur elle — et rien d'autre.
    miennes = await ok(await client.get(f"{API}/moi/donnees", headers=awa))
    assert (
        miennes["fiche"]["telephone"] == "+22376123456" and miennes["acces"]["role"] == "benevole"
    )
    assert miennes["demande"]["nom"] == "Awa Diallo" and len(miennes["missions"]) == 3
    declaree = next(m for m in miennes["missions"] if m["releve"])
    assert declaree["releve"]["mesures"] == {"vues": 120} and declaree["campagne"] == ref
    vide = await ok(await client.get(f"{API}/moi/donnees", headers=compte(99)))
    assert vide["demande"] is None and vide["acces"] is None and vide["missions"] == []

    etat = await ok(await client.get(OUBLI, headers=awa))
    assert etat["possible"] and etat["motif"] == ""
    assert etat["garde"] == {
        "demande": True, "acces": True, "fiche": True, "missions": 3, "signalements": 0,
        "messages": 0, "propositions": 0, "evenements": 0,
    }  # fmt: skip
    assert (await client.post(OUBLI, headers=awa)).status_code == 204

    # Plus d'accès, plus de demande ; une nouvelle demande reste possible.
    moi = await ok(await client.get(f"{API}/moi", headers=awa))
    assert moi["role"] is None and moi["demande"] is None
    assert (await ok(await client.get(f"{API}/demande", headers=awa)))["peut_demander"]
    assert await acces_donnes(client) == []
    apres = await ok(await client.get(OUBLI, headers=awa))
    assert apres["garde"] == {
        "demande": False, "acces": False, "fiche": False, "missions": 0, "signalements": 0,
        "messages": 0, "propositions": 0, "evenements": 0,
    }  # fmt: skip

    # La fiche est vidée, la mission à venir annulée, les lignes du passé restent sans nom.
    videe = await ok(await client.get(f"{API}/profils/{fiche['id']}", headers=PROPRIETAIRE))
    assert (videe["prenom"], videe["nom"], videe["telephone"]) == ("Fiche", "effacée", "")
    missions = await ok(
        await client.get(f"{API}/campagnes/{ref}/affectations", headers=PROPRIETAIRE)
    )
    etats = sorted((m["genre"], m["jour"], m["statut"]) for m in missions["affectations"])
    assert etats == [
        ("digitale", JOUR, "acceptee"),
        ("physique", JOUR, "realisee"),
        ("physique", "2026-12-05", "annulee"),
    ]
    assert {m["benevole"] for m in missions["affectations"]} == {"Fiche effacée"}
    bilan_apres = await ok(await client.get(f"{API}/campagnes/{ref}/bilan", headers=PROPRIETAIRE))
    assert bilan_apres["digital"] == bilan_avant["digital"]
    assert bilan_apres["heures_declarees"] == bilan_avant["heures_declarees"] == 3

    async with app.state.sessions() as session:
        lignes = (
            await session.execute(
                text("SELECT details::text FROM journal_audit WHERE action = 'compte.oublie'")
            )
        ).scalars()
        (details,) = list(lignes)
        ailleurs = (
            await session.execute(
                text(
                    "SELECT count(*) FROM profils WHERE prenom = 'Awa' OR telephone <> '' "
                    "UNION ALL SELECT count(*) FROM demandes_acces UNION ALL "
                    "SELECT count(*) FROM membres"
                )
            )
        ).scalars()
        assert list(ailleurs) == [0, 0, 0]
    assert '"fiche": "videe"' in details and '"missions_annulees": 1' in details
    assert "Awa" not in details and "Diallo" not in details


async def test_sans_mission_la_fiche_disparait(app: FastAPI, client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await campagne(client)
    awa, fiche = await benevole(client, 20, [ca["reference"]])
    assert (await client.post(OUBLI, headers=awa)).status_code == 204
    assert (
        await client.get(f"{API}/profils/{fiche['id']}", headers=PROPRIETAIRE)
    ).status_code == 404
    async with app.state.sessions() as session:
        assert await capacite.valeur(session, "profils") == 0
    assert "compte.oublie" in await journal(app)


async def test_une_simple_demande_s_efface_aussi(client: AsyncClient) -> None:
    binta = compte(11, "Binta")
    await demander(client, binta, nom="Binta Traoré")
    assert (await ok(await client.get(OUBLI, headers=binta)))["garde"]["demande"] is True
    assert (await client.post(OUBLI, headers=binta)).status_code == 204
    assert (await ok(await client.get(f"{API}/demande", headers=binta)))["demande"] is None
    page = await ok(await client.get(f"{API}/admin/demandes", headers=PROPRIETAIRE))
    assert page["demandes"] == [] and page["en_attente"] == 0
    # Sans rien à effacer, l'appel reste sans effet ; sans compte, il est refusé.
    assert (await client.post(OUBLI, headers=compte(12))).status_code == 204
    assert (await client.post(OUBLI)).status_code == 401


async def test_le_proprietaire_et_le_responsable_de_l_annuaire_restent(
    client: AsyncClient,
) -> None:
    ca = await campagne(client)
    mariam = compte(2, "Mariam")
    await habiliter(
        client, mariam, "responsable_benevoles", campagnes=[ca["reference"]], nom="Mariam"
    )
    (acces_mariam,) = await acces_donnes(client)
    await nommer_editeur(client, acces_mariam["id"])

    for entetes, mot in ((PROPRIETAIRE, "propriétaire"), (mariam, "annuaire")):
        etat = await ok(await client.get(OUBLI, headers=entetes))
        assert not etat["possible"] and mot in etat["motif"]
        refus = await client.post(OUBLI, headers=entetes)
        assert refus.status_code == 409 and mot in refus.json()["detail"]
    # Un autre responsable nommé, Mariam peut partir : son accès s'efface.
    await nommer_editeur(client)
    assert (await client.post(OUBLI, headers=mariam)).status_code == 204
    assert await acces_donnes(client) == []
    assert (await ok(await client.get(f"{API}/moi", headers=mariam)))["role"] is None
