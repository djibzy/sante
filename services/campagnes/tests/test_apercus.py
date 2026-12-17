"""Aperçus : le pilotage voit une campagne comme la voient un bénévole et un partenaire, en
lecture seule, avec les mêmes données que leurs espaces."""

from typing import Any

from httpx import AsyncClient

from .aides import (
    API,
    PROPRIETAIRE,
    benevole,
    campagne,
    compte,
    contenu_valide,
    habiliter,
    lancer,
    nommer_editeur,
    offre,
    ok,
    plan,
)
from .test_moyens import PDF, _deposer, _partenaire


def _sans_choix(espace: dict[str, Any]) -> dict[str, Any]:
    """L'espace d'un bénévole qui n'a encore rien pris."""
    return espace["campagnes"][0]


async def test_le_benevole_de_l_apercu_voit_ce_que_voit_un_benevole(client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await campagne(client)
    ref = ca["reference"]
    apercu = f"{API}/campagnes/{ref}/apercu/benevole"

    # En brouillon : rien n'est remis aux bénévoles, et l'aperçu le dit.
    brouillon = await ok(await client.get(apercu, headers=PROPRIETAIRE))
    assert brouillon["brouillon"] is True and brouillon["supports"] == {"campagnes": []}

    ca = await lancer(client, ca)
    contenu = await contenu_valide(client, ref)
    await plan(client, ref, [offre(contenu), offre(contenu, "tiktok", "video")])
    await _deposer(client, ref, "affiche.pdf", PDF, pour_benevoles=True)
    await _deposer(client, ref, "budget.pdf", PDF, categorie="autre")  # interne : jamais remis
    awa, _ = await benevole(client, 20, [ref])

    vu = await ok(await client.get(apercu, headers=PROPRIETAIRE))
    assert vu["brouillon"] is False and vu["ouverte"] is True
    reel = await ok(await client.get(f"{API}/espace-benevole/digital", headers=awa))
    assert vu["digital"]["campagnes"] == reel["campagnes"]
    offres = _sans_choix(vu["digital"])["plans"][0]["offres"]
    assert [o["nom_reseau"] for o in offres] == ["Facebook", "TikTok"]
    assert not any(o["choisie"] for o in offres) and "contenu_id" not in offres[0]
    supports = await ok(await client.get(f"{API}/espace-benevole/fichiers", headers=awa))
    assert vu["supports"] == supports
    assert [f["nom"] for f in vu["supports"]["campagnes"][0]["fichiers"]] == ["affiche.pdf"]

    # Awa prend une publication : l'aperçu reste celui d'un bénévole qui n'a rien pris.
    plan_ = _sans_choix(reel)["plans"][0]
    await ok(
        await client.post(
            f"{API}/espace-benevole/digital/choix",
            headers=awa,
            json={"plan_id": plan_["id"], "offres": [plan_["offres"][0]["id"]]},
        ),
        201,
    )
    apres = await ok(await client.get(apercu, headers=PROPRIETAIRE))
    assert _sans_choix(apres["digital"])["missions"] == []
    assert not any(o["choisie"] for o in _sans_choix(apres["digital"])["plans"][0]["offres"])


async def test_le_partenaire_de_l_apercu_voit_ce_que_voit_sa_structure(
    client: AsyncClient,
) -> None:
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    await _deposer(client, ref, "logo.pdf", PDF, categorie="identite", pour_partenaires=True)
    await _deposer(client, ref, "kit.pdf", PDF, pour_benevoles=True)
    apercu = f"{API}/campagnes/{ref}/apercu/partenaire"

    # Aucun partenariat consigné : un partenaire quelconque, sans ligne de soutien.
    vide = await ok(await client.get(apercu, headers=PROPRIETAIRE))
    assert vide["structure"] == "Un partenaire" and vide["structures"] == []
    assert vide["portail_ouvert"] is False
    assert vide["campagnes"][0]["partenariats"] == []
    assert [f["nom"] for f in vide["campagnes"][0]["fichiers"]] == ["logo.pdf"]

    moussa, structure = await _partenaire(
        client, await ok(await client.get(f"{API}/campagnes/{ref}", headers=PROPRIETAIRE))
    )
    await ok(
        await client.post(
            f"{API}/campagnes/{ref}/partenariats",
            headers=PROPRIETAIRE,
            json={
                "structure_id": structure["id"], "nature": "financier",
                "objet": "Impression des affiches", "montant_promis": 150000, "statut": "promis",
            },
        ),
        201,
    )  # fmt: skip
    vu = await ok(await client.get(f"{apercu}?structure={structure['id']}", headers=PROPRIETAIRE))
    reel = await ok(await client.get(f"{API}/espace-partenaire", headers=moussa))
    assert vu["structure"] == reel["structure"] == "Fondation Keneya"
    assert vu["campagnes"] == reel["campagnes"] and vu["portail_ouvert"] is True
    assert vu["structures"] == [{"id": structure["id"], "nom": "Fondation Keneya"}]

    # Une structure qui ne soutient pas la campagne : refusée.
    mairie = await ok(
        await client.post(f"{API}/structures", headers=PROPRIETAIRE, json={"nom": "Mairie"}), 201
    )
    assert (
        await client.get(f"{apercu}?structure={mairie['id']}", headers=PROPRIETAIRE)
    ).status_code == 404


async def test_seul_le_pilotage_ouvre_les_apercus(client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    chemins = [f"{API}/campagnes/{ref}/apercu/benevole", f"{API}/campagnes/{ref}/apercu/partenaire"]

    direction = compte(31, "Kadiatou")
    await habiliter(client, direction, "direction", campagnes=[ref], nom="Kadiatou")
    responsable = compte(30, "Mariam")
    await habiliter(client, responsable, "responsable_benevoles", campagnes=[ref], nom="Mariam")
    awa, _ = await benevole(client, 20, [ref])
    moussa, _ = await _partenaire(client, ca)
    autre = await campagne(client, nom="Autre campagne")
    for chemin in chemins:
        assert (await client.get(chemin, headers=direction)).status_code == 200
        for refuse in (responsable, awa, moussa):
            assert (await client.get(chemin, headers=refuse)).status_code == 403
        # Hors de son périmètre, une direction ne voit pas la campagne.
        ailleurs = chemin.replace(ref, autre["reference"])
        assert (await client.get(ailleurs, headers=direction)).status_code == 404
