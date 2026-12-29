"""Le catalogue des missions : ce que chacun y voit, s'y inscrire, et ce que les partenaires
proposent."""

from typing import Any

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
    habiliter,
    journal,
    lancer,
    nommer_editeur,
    offre,
    ok,
    plan,
)

BENEVOLE = f"{API}/espace-benevole"
PARTENAIRE = f"{API}/espace-partenaire"
PROPOSITIONS = f"{API}/admin/propositions"


async def _ouverte(client: AsyncClient, **autres: Any) -> dict[str, Any]:
    """Une campagne en cours dont le recrutement est ouvert à tous."""
    return await lancer(client, await campagne(client, recrutement_ouvert=True, **autres))


async def _structure(client: AsyncClient, nom: str = "Association Jigi") -> dict[str, Any]:
    resultat: dict[str, Any] = await ok(
        await client.post(f"{API}/structures", headers=PROPRIETAIRE, json={"nom": nom}), 201
    )
    return resultat


async def _partenaire(
    client: AsyncClient, numero: int, campagnes: list[str], structure: dict[str, Any]
) -> dict[str, str]:
    qui = compte(numero, "Oumar Traoré")
    await habiliter(
        client, qui, "partenaire", campagnes=campagnes, structure_id=structure["id"], nom="Oumar"
    )
    return qui


def _etats(catalogue: dict[str, Any]) -> dict[str, str]:
    return {m["titre"]: m["etat"] for m in catalogue["missions"]}


async def test_le_catalogue_se_lit_sans_compte(client: AsyncClient) -> None:
    ca = await _ouverte(client)
    reference = ca["reference"]
    await activite(
        client,
        reference,
        titre="Stand au marché",
        jour="2026-12-05",
        places=2,
        description="Accueillir et orienter.",
    )
    await activite(client, reference, titre="Hier", jour="2026-11-30", places=2)
    await activite(client, reference, titre="Il y a longtemps", jour="2026-08-01", places=2)
    await activite(
        client, reference, titre="Annulée", jour="2026-12-06", places=2, statut="annulee"
    )
    fermee = await lancer(client, await campagne(client, nom="Entre nous"))
    await activite(client, fermee["reference"], titre="Réservée", jour="2026-12-05", places=2)
    brouillon = await campagne(client, nom="Brouillon", recrutement_ouvert=True)
    await activite(client, brouillon["reference"], titre="Pas annoncée", places=2)

    catalogue = await ok(await client.get(f"{API}/catalogue"))
    # Les jours à venir d'abord ; sans places (la causerie confiée par l'équipe), rien.
    assert list(_etats(catalogue).items()) == [("Stand au marché", "ouverte"), ("Hier", "passee")]
    stand = catalogue["missions"][0]
    assert (stand["libres"], stand["commune"]) == (2, "Bamako")
    assert stand["description"] == "Accueillir et orienter."
    # Ce qu'une affiche dirait, pas plus.
    assert not {"responsable", "prevu", "preuve"} & set(stand)
    assert (stand["lieu"], stand["referent"]) == ("", "")
    (annoncee,) = catalogue["campagnes"]
    assert (annoncee["reference"], annoncee["missions_ouvertes"]) == (reference, 1)
    assert not {"constat", "taille_audience", "objectif_partenaire", "public"} & set(annoncee)


async def test_les_missions_sont_classees_par_type(client: AsyncClient) -> None:
    ca = await _ouverte(client)
    reference = ca["reference"]
    for nature in ("terrain", "formation", "creation", "direct"):
        await activite(
            client, reference, titre=nature, nature=nature, jour="2026-12-05", places=2, lieu="Ici"
        )
    texte = await contenu_valide(client, reference)
    await plan(client, reference, [offre(texte), offre(texte, "whatsapp", "statut")])
    # Programmée : elle reste cachée jusqu'à son heure. Texte corrigé : plus rien à publier.
    await plan(
        client, reference, [offre(texte)], jour="2026-12-09", ouvre_le="2026-12-08T08:00:00Z"
    )
    catalogue = await ok(await client.get(f"{API}/catalogue"))
    assert [(t["cle"], t["famille"]) for t in catalogue["types"]] == [
        ("terrain", "terrain"),
        ("formation", "terrain"),
        ("creation", "en_ligne"),
        ("publication", "en_ligne"),
        ("direct", "en_ligne"),
    ]
    (campagne_,) = catalogue["campagnes"]
    assert {t["type"]: t["nombre"] for t in campagne_["types"]} == {
        "terrain": 1,
        "formation": 1,
        "creation": 1,
        "publication": 1,
        "direct": 1,
    }
    (publication,) = [m for m in catalogue["missions"] if m["type"] == "publication"]
    assert (publication["etat"], publication["places"]) == ("ouverte", None)
    assert publication["reseaux"] == ["Facebook", "WhatsApp"]
    # Le texte à publier et les offres ne se lisent qu'une fois connecté.
    assert publication["offres"] == [] and publication["description"] == ""


async def test_rejoindre_une_campagne_puis_publier(client: AsyncClient, app: FastAPI) -> None:
    await nommer_editeur(client)
    sienne = await lancer(client, await campagne(client))
    autre = await _ouverte(client, nom="Eau propre")
    fermee = await lancer(client, await campagne(client, nom="Entre nous"))
    texte = await contenu_valide(client, autre["reference"])
    propose = await plan(client, autre["reference"], [offre(texte)])
    awa, _ = await benevole(client, 70, [sienne["reference"]], telephone="76 00 00 70")
    choix = {"plan_id": propose["id"], "offres": [propose["offres"][0]["id"]]}
    await ok(await client.post(f"{BENEVOLE}/digital/choix", headers=awa, json=choix), 409)
    for reference, attendu in ((fermee["reference"], 404), (autre["reference"], 200)):
        await ok(
            await client.post(f"{BENEVOLE}/campagnes/{reference}/inscription", headers=awa),
            attendu,
        )
    await ok(await client.post(f"{BENEVOLE}/digital/choix", headers=awa, json=choix), 201)
    catalogue = await ok(await client.get(f"{BENEVOLE}/catalogue", headers=awa))
    assert [(m["titre"], m["inscrit"]) for m in catalogue["missions"]] == [
        ("Publier sur facebook", True)
    ]
    assert {c["reference"]: c["rejointe"] for c in catalogue["campagnes"]} == {
        sienne["reference"]: True,
        autre["reference"]: True,
    }
    assert (await journal(app)).count("campagne.rejointe") == 1


async def test_un_benevole_s_inscrit_dans_une_campagne_qui_recrute(
    client: AsyncClient, app: FastAPI
) -> None:
    await nommer_editeur(client)
    sienne = await lancer(client, await campagne(client))
    autre = await _ouverte(client, nom="Eau propre")
    seance = await activite(client, autre["reference"], titre="Porte à porte", places=1)
    awa, _ = await benevole(client, 70, [sienne["reference"]], telephone="76 00 00 70")
    catalogue = await ok(await client.get(f"{BENEVOLE}/catalogue", headers=awa))
    (vue,) = catalogue["missions"]
    assert (vue["etat"], vue["inscrit"], vue["lieu"]) == ("ouverte", False, "Lycée de Lafiabougou")

    prendre = f"{BENEVOLE}/activites/{seance['id']}/participation"
    await ok(await client.post(prendre, headers=awa), 201)
    # Elle a rejoint la campagne : sa mission est dans son espace, et la place est prise.
    espace = await ok(await client.get(BENEVOLE, headers=awa))
    assert {c["reference"] for c in espace["campagnes"]} == {
        sienne["reference"],
        autre["reference"],
    }
    assert [m["titre"] for m in espace["missions"]] == ["Porte à porte"]
    (vue,) = (await ok(await client.get(f"{BENEVOLE}/catalogue", headers=awa)))["missions"]
    assert (vue["etat"], vue["inscrit"], vue["libres"]) == ("complete", True, 0)
    assert "affectation.inscription" in await journal(app)


async def test_l_equipe_ne_gagne_pas_d_acces_par_une_mission(client: AsyncClient) -> None:
    """Une direction limitée à une campagne ne rejoint pas une autre sous sa casquette."""
    sienne = await lancer(client, await campagne(client))
    autre = await _ouverte(client, nom="Eau propre")
    seance = await activite(client, autre["reference"], titre="Porte à porte", places=3)
    issa = compte(41, "Issa Koné")
    await habiliter(client, issa, "direction", campagnes=[sienne["reference"]], nom="Issa Koné")
    assert (await ok(await client.get(f"{BENEVOLE}/catalogue", headers=issa)))["missions"] == []
    prendre = f"{BENEVOLE}/activites/{seance['id']}/participation"
    await ok(await client.post(prendre, headers=issa), 404)
    await ok(await client.get(f"{API}/campagnes/{autre['reference']}", headers=issa), 404)


async def test_un_partenaire_prend_part_a_une_mission(client: AsyncClient, app: FastAPI) -> None:
    sienne = await campagne(client, portail_partenaire=True)
    autre = await _ouverte(client, nom="Eau propre", portail_partenaire=True)
    seance = await activite(client, autre["reference"], titre="Stand", places=3)
    structure = await _structure(client)
    oumar = await _partenaire(client, 50, [sienne["reference"]], structure)
    corps = {"activite_id": seance["id"], "nature": "materiel", "apport": "Deux tentes"}
    envoyee = await ok(
        await client.post(f"{PARTENAIRE}/participations", headers=oumar, json=corps), 201
    )
    assert (envoyee["statut"], envoyee["mission"]["titre"]) == ("en_attente", "Stand")
    await ok(await client.post(f"{PARTENAIRE}/participations", headers=oumar, json=corps), 409)
    (vue,) = (await ok(await client.get(f"{PARTENAIRE}/catalogue", headers=oumar)))["missions"]
    assert (vue["proposition"], vue["referent"]) == ("en_attente", "")
    # Rien ne s'ouvre avant la réponse.
    espace = await ok(await client.get(PARTENAIRE, headers=oumar))
    assert [c["reference"] for c in espace["campagnes"]] == [sienne["reference"]]

    page = await ok(await client.get(PROPOSITIONS, headers=PROPRIETAIRE))
    assert (page["en_attente"], page["propositions"][0]["structure"]) == (1, "Association Jigi")
    reponse = f"{PROPOSITIONS}/{envoyee['id']}/reponse"
    accord = {"reponse": "accepter", "note": "Merci !", "revision_attendue": envoyee["revision"]}
    await ok(await client.post(reponse, headers=oumar, json=accord), 403)
    await ok(await client.post(reponse, headers=PROPRIETAIRE, json=accord))
    await ok(await client.post(reponse, headers=PROPRIETAIRE, json=accord), 409)
    (mienne,) = await ok(await client.get(f"{PARTENAIRE}/propositions", headers=oumar))
    assert (mienne["statut"], mienne["reponse"]) == ("acceptee", "Merci !")
    espace = await ok(await client.get(PARTENAIRE, headers=oumar))
    rejointe = next(c for c in espace["campagnes"] if c["reference"] == autre["reference"])
    assert rejointe["partenariats"][0]["objet"] == "Deux tentes (Mission : Stand)"
    assert {"proposition.envoyee", "proposition.acceptee"} <= set(await journal(app))


async def test_un_partenaire_propose_sa_campagne(client: AsyncClient) -> None:
    sienne = await campagne(client, portail_partenaire=True)
    structure = await _structure(client)
    oumar = await _partenaire(client, 50, [sienne["reference"]], structure)
    corps = {
        "nom": "Semaine de l'allaitement",
        "objectif": "Informer les jeunes mères",
        "commune": "Ségou",
        "debut_le": "2027-02-01",
        "fin_le": "2027-02-07",
    }
    url = f"{PARTENAIRE}/campagnes"
    await ok(await client.post(url, headers=oumar, json={**corps, "fin_le": "2027-01-01"}), 422)
    proposee = await ok(await client.post(url, headers=oumar, json=corps), 201)
    # Rien d'annoncé, ni pour le public ni dans la liste de l'équipe.
    assert (await ok(await client.get(f"{API}/catalogue")))["campagnes"] == []
    assert len(await ok(await client.get(f"{API}/campagnes", headers=PROPRIETAIRE))) == 1
    acceptee = await ok(
        await client.post(
            f"{PROPOSITIONS}/{proposee['id']}/reponse",
            headers=PROPRIETAIRE,
            json={"reponse": "accepter", "revision_attendue": proposee["revision"]},
        )
    )
    ouverte = await ok(
        await client.get(f"{API}/campagnes/{acceptee['campagne']}", headers=PROPRIETAIRE)
    )
    assert (ouverte["cycle"], ouverte["nom"]) == ("brouillon", "Semaine de l'allaitement")
    espace = await ok(await client.get(PARTENAIRE, headers=oumar))
    assert acceptee["campagne"] in {c["reference"] for c in espace["campagnes"]}


async def test_retirer_decliner_et_les_refus(client: AsyncClient) -> None:
    ca = await _ouverte(client)
    seance = await activite(client, ca["reference"], places=3)
    cachee = await lancer(client, await campagne(client, nom="Entre nous"))
    secrete = await activite(client, cachee["reference"], places=3)
    oumar = await _partenaire(client, 50, [ca["reference"]], await _structure(client))
    autre = await _partenaire(client, 51, [ca["reference"]], await _structure(client, "Autre"))
    url = f"{PARTENAIRE}/participations"
    await ok(
        await client.post(
            url, headers=oumar, json={"activite_id": secrete["id"], "nature": "lieu"}
        ),
        404,
    )
    corps = {"activite_id": seance["id"], "nature": "lieu"}
    p = await ok(await client.post(url, headers=oumar, json=corps), 201)
    retrait = f"{PARTENAIRE}/propositions/{p['id']}/retrait"
    await ok(await client.post(retrait, headers=autre), 404)
    await ok(await client.post(retrait, headers=oumar))
    assert await ok(await client.get(f"{PARTENAIRE}/propositions", headers=oumar)) == []
    # Retirée, elle peut se refaire ; déclinée aussi.
    p = await ok(await client.post(url, headers=oumar, json=corps), 201)
    await ok(
        await client.post(
            f"{PROPOSITIONS}/{p['id']}/reponse",
            headers=PROPRIETAIRE,
            json={"reponse": "decliner", "note": "Complet", "revision_attendue": p["revision"]},
        )
    )
    p = await ok(await client.post(url, headers=oumar, json=corps), 201)

    # Son compte effacé, la proposition sans réponse part avec lui.
    donnees = await ok(await client.get(f"{API}/moi/donnees", headers=oumar))
    assert len(donnees["propositions"]) == 3
    await ok(await client.post(f"{API}/moi/oubli", headers=oumar), 204)
    page = await ok(await client.get(PROPOSITIONS, headers=PROPRIETAIRE))
    assert page["en_attente"] == 0
