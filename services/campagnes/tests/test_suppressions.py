"""Retirer ce qui a été créé par erreur — et seulement cela : rien de ce qui a servi ne part."""

from fastapi import FastAPI
from httpx import AsyncClient

from .aides import (
    API,
    PROPRIETAIRE,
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


async def _supprimer(client: AsyncClient, chemin: str, par: dict[str, str] = PROPRIETAIRE) -> int:
    reponse = await client.delete(f"{API}{chemin}", headers=par)
    return int(reponse.status_code)


async def test_un_brouillon_se_supprime(app: FastAPI, client: AsyncClient) -> None:
    ca = await campagne(client, nom="Créée par erreur")
    ref = ca["reference"]
    seance = await activite(client, ref)
    contenu = await contenu_valide(client, ref)
    brouillon = await plan(client, ref, [offre(contenu)], statut="brouillon")

    # Un contenu cité par un plan reste tant que le plan le cite.
    assert await _supprimer(client, f"/contenus/{contenu['id']}") == 409
    assert await _supprimer(client, f"/plans-digitaux/{brouillon['id']}") == 204
    assert await _supprimer(client, f"/contenus/{contenu['id']}") == 204
    assert await _supprimer(client, f"/activites/{seance['id']}") == 204
    assert await _supprimer(client, f"/activites/{seance['id']}") == 404
    assert await _supprimer(client, f"/campagnes/{ref}") == 204
    assert (await client.get(f"{API}/campagnes/{ref}", headers=PROPRIETAIRE)).status_code == 404
    actions = await journal(app)
    for attendue in (
        "digital.plan_supprime",
        "contenu.supprime",
        "activite.supprimee",
        "campagne.supprimee",
    ):
        assert attendue in actions


async def test_une_campagne_avec_son_contenu_part_entiere(client: AsyncClient) -> None:
    """Brouillon jamais lancé, avec activités, contenus et plan : tout part en une fois."""
    ca = await campagne(client)
    ref = ca["reference"]
    await activite(client, ref)
    contenu = await contenu_valide(client, ref)
    await plan(client, ref, [offre(contenu)], statut="brouillon")
    assert await _supprimer(client, f"/campagnes/{ref}") == 204
    assert await ok(await client.get(f"{API}/campagnes", headers=PROPRIETAIRE)) == []


async def test_ce_qui_a_servi_ne_se_supprime_pas(client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    seance = (await ok(await client.get(f"{API}/campagnes/{ref}/activites", headers=PROPRIETAIRE)))[
        0
    ]
    contenu = await contenu_valide(client, ref)
    du_jour = await plan(client, ref, [offre(contenu)])
    awa, fiche = await benevole(client, 20, [ref])

    # Une campagne lancée se clôture ; une campagne de terrain lancée garde une activité.
    assert await _supprimer(client, f"/campagnes/{ref}") == 409
    assert await _supprimer(client, f"/activites/{seance['id']}") == 409
    # Une activité qui porte une mission, ou un comptage.
    seconde = await activite(client, ref, titre="Stand au marché")
    await mission(client, ref, fiche, seconde)
    assert await _supprimer(client, f"/activites/{seconde['id']}") == 409
    tenue = await activite(
        client, ref, titre="Causerie tenue", statut="realisee", observe=42, preuve="Feuille n° 3"
    )
    assert await _supprimer(client, f"/activites/{tenue['id']}") == 409
    libre = await activite(client, ref, titre="Jamais tenue")
    assert await _supprimer(client, f"/activites/{libre['id']}") == 204
    # Un plan où un bénévole a choisi se ferme, il ne se supprime pas.
    choix = {"plan_id": du_jour["id"], "offres": [du_jour["offres"][0]["id"]]}
    await ok(
        await client.post(f"{API}/espace-benevole/digital/choix", json=choix, headers=awa), 201
    )
    assert await _supprimer(client, f"/plans-digitaux/{du_jour['id']}") == 409
    # Un contenu publié fait partie de la campagne.
    publie = await ok(
        await client.patch(
            f"{API}/contenus/{contenu['id']}",
            headers=PROPRIETAIRE,
            json={
                "titre": contenu["titre"],
                "format": contenu["format"],
                "canal": contenu["canal"],
                "texte_publication": contenu["texte_publication"],
                "statut": "publie",
                "lien": "https://www.facebook.com/yasal/posts/1",
                "revision_attendue": contenu["revision"],
            },
        )
    )
    assert publie["statut"] == "publie"
    assert await _supprimer(client, f"/contenus/{contenu['id']}") == 409


async def test_qui_supprime_quoi(client: AsyncClient) -> None:
    ca = await campagne(client)
    autre = await campagne(client, nom="Demandée")
    ref = ca["reference"]
    contenu = await contenu_valide(client, ref)
    seance = await activite(client, ref)
    mariam, limitee = compte(2, "Mariam"), compte(3, "Direction limitée")
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[ref], nom="Mariam")
    await habiliter(client, limitee, "direction", campagnes=[ref], nom="Limitée")

    # Le responsable des bénévoles tient les activités, pas les contenus ni les campagnes.
    assert await _supprimer(client, f"/contenus/{contenu['id']}", mariam) == 403
    assert await _supprimer(client, f"/campagnes/{ref}", mariam) == 403
    assert await _supprimer(client, f"/activites/{seance['id']}", mariam) == 204
    # Une direction limitée à une campagne ne la supprime pas, et ne voit pas les autres.
    assert await _supprimer(client, f"/campagnes/{ref}", limitee) == 403
    hors_perimetre = await activite(client, autre["reference"])
    assert await _supprimer(client, f"/activites/{hors_perimetre['id']}", limitee) == 404
    # Des accès nomment la campagne : elle reste tant qu'ils la nomment.
    assert await _supprimer(client, f"/campagnes/{ref}") == 409
    # Une personne a demandé à la rejoindre : on lui répond d'abord.
    await ok(
        await client.patch(
            f"{API}/campagnes/{autre['reference']}",
            headers=PROPRIETAIRE,
            json={"nom": autre["nom"], "recrutement_ouvert": True, "revision_attendue": 1},
        )
    )
    await demander(client, compte(10), campagne=autre["reference"])
    assert await _supprimer(client, f"/campagnes/{autre['reference']}") == 409


async def test_une_structure_liee_reste(client: AsyncClient) -> None:
    async def structure(nom: str) -> dict[str, str]:
        creee: dict[str, str] = await ok(
            await client.post(f"{API}/structures", json={"nom": nom}, headers=PROPRIETAIRE), 201
        )
        return creee

    liee, libre = await structure("Lycée de Lafiabougou"), await structure("Saisie en double")
    await campagne(client, structure_id=liee["id"])
    assert await _supprimer(client, f"/structures/{liee['id']}") == 409
    assert await _supprimer(client, f"/structures/{libre['id']}") == 204
    noms = [s["nom"] for s in await ok(await client.get(f"{API}/structures", headers=PROPRIETAIRE))]
    assert noms == ["Lycée de Lafiabougou"]


async def _definitivement(
    client: AsyncClient, reference: str, confirmation: str, par: dict[str, str] = PROPRIETAIRE
) -> int:
    reponse = await client.post(
        f"{API}/campagnes/{reference}/suppression-definitive",
        json={"confirmation": confirmation},
        headers=par,
    )
    return int(reponse.status_code)


async def test_le_proprietaire_supprime_une_campagne_qui_a_servi(
    app: FastAPI, client: AsyncClient
) -> None:
    """Lancée, avec missions, choix digitaux, accès et demandes : tout part, sauf les bénévoles."""
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client, nom="Ancienne campagne"))
    ref = ca["reference"]
    gardee = await campagne(client, nom="Celle qu'on garde")
    seance = (await ok(await client.get(f"{API}/campagnes/{ref}/activites", headers=PROPRIETAIRE)))[
        0
    ]
    contenu = await contenu_valide(client, ref)
    du_jour = await plan(client, ref, [offre(contenu)])
    awa, fiche = await benevole(client, 20, [ref, gardee["reference"]])
    await mission(client, ref, fiche, seance)
    choix = {"plan_id": du_jour["id"], "offres": [du_jour["offres"][0]["id"]]}
    await ok(
        await client.post(f"{API}/espace-benevole/digital/choix", json=choix, headers=awa), 201
    )
    direction = compte(3, "Direction")
    await habiliter(client, direction, "direction", campagnes=[ref], nom="Direction")
    fiches_avant = await ok(await client.get(f"{API}/profils", headers=PROPRIETAIRE))

    # La suppression ordinaire refuse ; seule la définitive, retapée, passe.
    assert await _supprimer(client, f"/campagnes/{ref}") == 409
    assert await _definitivement(client, ref, ref, direction) == 403
    assert await _definitivement(client, ref, "autre chose") == 422
    assert await _definitivement(client, ref, ref.lower()) == 204

    assert (await client.get(f"{API}/campagnes/{ref}", headers=PROPRIETAIRE)).status_code == 404
    restantes = await ok(await client.get(f"{API}/campagnes", headers=PROPRIETAIRE))
    assert [c["reference"] for c in restantes] == [gardee["reference"]]
    # Les bénévoles restent : la fiche, et le compte qui garde l'autre campagne.
    assert await ok(await client.get(f"{API}/profils", headers=PROPRIETAIRE)) == fiches_avant
    assert (await client.get(f"{API}/espace-benevole", headers=awa)).status_code == 200
    assert "campagne.supprimee_definitivement" in await journal(app)


async def test_une_campagne_supprimee_definitivement_garde_les_demandes(
    client: AsyncClient,
) -> None:
    ca = await campagne(client)
    await ok(
        await client.patch(
            f"{API}/campagnes/{ca['reference']}",
            headers=PROPRIETAIRE,
            json={"nom": ca["nom"], "recrutement_ouvert": True, "revision_attendue": 1},
        )
    )
    await demander(client, compte(10), campagne=ca["reference"])
    assert await _definitivement(client, ca["reference"], ca["reference"]) == 204
    demandes = await ok(
        await client.get(
            f"{API}/admin/demandes", params={"statut": "en_attente"}, headers=PROPRIETAIRE
        )
    )
    assert demandes["en_attente"] == 1
