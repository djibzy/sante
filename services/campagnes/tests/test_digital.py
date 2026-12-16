"""Missions digitales : le plan et ses offres, le choix borné, le relevé cumulatif, la relecture,
la synthèse sans petits nombres — et qui voit quoi."""

from datetime import UTC, date, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy import text

from campagnes import horloge, vues
from campagnes.models import PlanDigital

from .aides import (
    API,
    JOUR,
    PROPRIETAIRE,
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

ESPACE = f"{API}/espace-benevole/digital"
LIEN = "https://www.facebook.com/awa/posts/123"
LENDEMAIN = "2026-12-02"


async def _choisir(
    client: AsyncClient, entetes: dict[str, str], plan_: dict[str, Any], *indices: int
) -> Any:
    return await client.post(
        f"{ESPACE}/choix",
        headers=entetes,
        json={"plan_id": plan_["id"], "offres": [plan_["offres"][i]["id"] for i in indices]},
    )


async def _missions(client: AsyncClient, entetes: dict[str, str]) -> list[dict[str, Any]]:
    espace = await ok(await client.get(ESPACE, headers=entetes))
    return [m for c in espace["campagnes"] for m in c["missions"]]


def _releve(mission: dict[str, Any], revision: int = 0, **autres: Any) -> dict[str, Any]:
    return {
        "affectation_id": mission["id"],
        "publie_le": f"{JOUR}T08:00:00Z",
        "observe_le": f"{JOUR}T10:00:00Z",
        "lien_publication": LIEN,
        "mesures": {"vues": 120, "reactions": 14},
        "revision_attendue": revision,
        **autres,
    }


async def _declarer(client: AsyncClient, entetes: dict[str, str], corps: dict[str, Any]) -> Any:
    return await client.post(f"{ESPACE}/releves", json=corps, headers=entetes)


async def _relire(
    client: AsyncClient, releve: dict[str, Any], decision: str = "relu", motif: str = ""
) -> Any:
    motif = motif or ("declaration_confirmee" if decision == "relu" else "incoherent")
    return await client.post(
        f"{API}/releves-digitaux/{releve['id']}/revue",
        headers=PROPRIETAIRE,
        json={"decision": decision, "motif": motif, "revision_attendue": releve["revision"]},
    )


async def _decor(client: AsyncClient) -> tuple[dict[str, Any], dict[str, Any]]:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    return ca, await contenu_valide(client, ca["reference"])


async def test_le_plan_cite_des_contenus_valides(client: AsyncClient) -> None:
    ca, contenu = await _decor(client)
    reference = ca["reference"]
    facebook, statut = offre(contenu), offre(contenu, "whatsapp", "statut")
    refus = [
        {"offres": [offre(contenu, "myspace", "publication")]},
        {"offres": [offre(contenu, "whatsapp", "reel")]},  # format inconnu de ce réseau
        {"offres": [facebook, facebook]},  # une offre par réseau et format
        {"offres": [facebook], "mode_choix": "unique", "max_choix": 2},
        {"offres": [facebook], "mode_choix": "multiple", "max_choix": 3},
        {"offres": [facebook], "jour": "2027-03-01"},  # hors campagne
        {"offres": [{**facebook, "contenu_version": 7}]},  # version jamais validée
        {"offres": [{**facebook, "lien_ressource": "http://exemple.ml/kit"}]},
        {"offres": [{**facebook, "contenu_id": "00000000-0000-7000-8000-000000000000"}]},
        {"offres": []},
    ]
    for corps in refus:
        await plan(client, reference, attendu=422, **corps)

    brouillon = await ok(
        await client.post(
            f"{API}/campagnes/{reference}/contenus",
            json={"titre": "Pas encore relu", "texte_publication": "Texte en préparation."},
            headers=PROPRIETAIRE,
        ),
        201,
    )
    await plan(client, reference, [offre(brouillon)], attendu=422)  # publier exige la validation
    en_preparation = await plan(
        client, reference, [offre(brouillon)], statut="brouillon", jour="2026-12-02"
    )
    assert en_preparation["offres"][0]["contenu_valide"] is False

    publie = await plan(client, reference, [facebook, statut], mode_choix="multiple", max_choix=2)
    assert [o["nom_reseau"] for o in publie["offres"]] == ["Facebook", "WhatsApp"]
    assert publie["offres"][1]["lien_possible"] is False
    assert [m["cle"] for m in publie["offres"][1]["mesures"]] == ["vues"]
    # Plusieurs missions peuvent couvrir le même jour, comme plusieurs vidéos d'une chaîne.
    await plan(client, reference, [facebook])

    # Le responsable des bénévoles voit les plans publiés, sans synthèse ni objectifs.
    mariam = compte(2, "Mariam")
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[reference])
    vue = await ok(await client.get(f"{API}/campagnes/{reference}/digital", headers=mariam))
    assert vue["pilotage"] is False and set(vue) == {"pilotage", "plans"}
    assert [p["jour"] for p in vue["plans"]] == [JOUR, JOUR]
    assert "contenu_id" not in vue["plans"][0]["offres"][0]
    ecrire = await client.post(
        f"{API}/campagnes/{reference}/digital/plans",
        json={"jour": "2026-12-05", "offres": [facebook]},
        headers=mariam,
    )
    assert ecrire.status_code == 403
    tableau = await ok(
        await client.get(f"{API}/campagnes/{reference}/digital", headers=PROPRIETAIRE)
    )
    assert tableau["pilotage"] and len(tableau["plans"]) == 3
    assert [c["titre"] for c in tableau["contenus_valides"]] == ["Où se faire dépister"]


async def test_le_choix_est_borne(app: FastAPI, client: AsyncClient) -> None:
    ca, contenu = await _decor(client)
    reference = ca["reference"]
    awa, _ = await benevole(client, 10, [reference])
    binta, _ = await benevole(client, 11, [reference], prenom="Binta", nom="Koné")
    unique = await plan(client, reference, [offre(contenu), offre(contenu, "tiktok", "video")])

    espace = await ok(await client.get(ESPACE, headers=awa))
    vu = espace["campagnes"][0]["plans"][0]
    assert vu["restants"] == 1 and vu["ouvert"] and len(vu["offres"]) == 2
    assert vu["offres"][0]["texte_publication"].startswith("Le dépistage est gratuit")
    assert "contenu_id" not in vu["offres"][0]

    assert (await _choisir(client, awa, unique, 0, 1)).status_code == 409  # un seul choix
    assert (await _choisir(client, awa, unique, 0, 0)).status_code == 422
    premier = await ok(await _choisir(client, awa, unique, 0), 201)
    assert len(premier["missions"]) == 1
    encore = await ok(await _choisir(client, awa, unique, 0), 201)
    assert encore == {"missions": [], "deja_choisies": True}  # redemander ne double rien
    assert (await _choisir(client, awa, unique, 1)).status_code == 409
    missions = await _missions(client, awa)
    assert [(m["nom_reseau"], m["statut"]) for m in missions] == [("Facebook", "acceptee")]
    assert await _missions(client, binta) == []

    # Annulée par le référent, la mission ne se reprend pas seule.
    liste = await ok(
        await client.get(
            f"{API}/campagnes/{reference}/affectations?genre=digitale", headers=PROPRIETAIRE
        )
    )
    mission = liste["affectations"][0]
    corps = {
        "profil_id": mission["profil_id"],
        "activite_id": mission["profil_id"],  # elle n'a pas d'activité : peu importe laquelle
        "titre": "Changer",
        "referent": "Mariam",
        "revision_attendue": mission["revision"],
    }
    circuit = await client.patch(
        f"{API}/affectations/{mission['id']}", json=corps, headers=PROPRIETAIRE
    )
    assert circuit.status_code == 409  # une mission digitale ne se corrige pas comme une présence
    await ok(
        await client.post(
            f"{API}/affectations/{mission['id']}/annulation",
            json={"revision_attendue": mission["revision"]},
            headers=PROPRIETAIRE,
        )
    )
    assert (await _choisir(client, awa, unique, 0)).status_code == 409

    # Plan fermé : plus de nouveaux choix, les missions prises restent visibles de leur auteur.
    assert (await ok(await _choisir(client, binta, unique, 1), 201))["missions"]
    ferme = {
        "jour": JOUR,
        "statut": "ferme",
        "offres": [{**o, "id": u["id"]} for o, u in zip(
            [offre(contenu), offre(contenu, "tiktok", "video")], unique["offres"], strict=True
        )],
        "revision_attendue": unique["revision"],
    }  # fmt: skip
    url = f"{API}/plans-digitaux/{unique['id']}"
    retirer = {**ferme, "offres": ferme["offres"][:1]}
    assert (await client.put(url, json=retirer, headers=PROPRIETAIRE)).status_code == 409
    changer = {
        **ferme,
        "offres": [{**ferme["offres"][0], "reseau": "instagram"}, ferme["offres"][1]],
    }
    assert (await client.put(url, json=changer, headers=PROPRIETAIRE)).status_code == 409
    assert (
        await client.put(url, json={**ferme, "statut": "brouillon"}, headers=PROPRIETAIRE)
    ).status_code == 409
    await ok(await client.put(url, json=ferme, headers=PROPRIETAIRE))
    assert (await client.put(url, json=ferme, headers=PROPRIETAIRE)).status_code == 409  # révision
    carine, _ = await benevole(client, 12, [reference], prenom="Carine", nom="Sidibé")
    assert (await _choisir(client, carine, unique, 1)).status_code == 409
    assert (await ok(await client.get(ESPACE, headers=carine)))["campagnes"][0]["plans"] == []
    vu_binta = (await ok(await client.get(ESPACE, headers=binta)))["campagnes"][0]["plans"][0]
    assert [o["nom_reseau"] for o in vu_binta["offres"]] == ["TikTok"] and not vu_binta["ouvert"]
    assert "digital.choix" in await journal(app)


async def test_choix_multiple_perimetre_et_plafond(app: FastAPI, client: AsyncClient) -> None:
    ca, contenu = await _decor(client)
    autre = await lancer(client, await campagne(client, nom="Autre campagne"))
    ailleurs = await plan(
        client, autre["reference"], [offre(await contenu_valide(client, autre["reference"]))]
    )
    awa, _ = await benevole(client, 10, [ca["reference"]])
    offres = [
        offre(contenu),
        offre(contenu, "instagram", "story"),
        offre(contenu, "x", "publication"),
    ]
    multiple = await plan(client, ca["reference"], offres, mode_choix="multiple", max_choix=2)

    assert (
        await _choisir(client, awa, ailleurs, 0)
    ).status_code == 409  # plan d'une autre campagne
    assert (await _choisir(client, awa, multiple, 0, 1, 2)).status_code == 409
    assert len((await ok(await _choisir(client, awa, multiple, 0), 201))["missions"]) == 1
    app.state.parametres.affectations_max = 1
    assert (await _choisir(client, awa, multiple, 1)).status_code == 409  # plafond de missions
    app.state.parametres.affectations_max = 20000
    assert len((await ok(await _choisir(client, awa, multiple, 0, 1), 201))["missions"]) == 1
    assert (await _choisir(client, awa, multiple, 2)).status_code == 409
    vu = (await ok(await client.get(ESPACE, headers=awa)))["campagnes"][0]["plans"][0]
    assert vu["restants"] == 0 and [o["choisie"] for o in vu["offres"]] == [True, True, False]

    # Le texte corrigé n'est plus remis tant qu'il n'est pas revalidé ; l'offre non choisie
    # disparaît.
    await ok(
        await client.patch(
            f"{API}/contenus/{contenu['id']}",
            json={"titre": contenu["titre"], "texte_publication": "Nouveau texte, pas encore relu.",
                  "statut": "a_valider", "revision_attendue": contenu["revision"]},
            headers=PROPRIETAIRE,
        )
    )  # fmt: skip
    vu = (await ok(await client.get(ESPACE, headers=awa)))["campagnes"][0]["plans"][0]
    assert [o["texte_publication"] for o in vu["offres"]] == ["", ""]
    binta, _ = await benevole(client, 11, [ca["reference"]], prenom="Binta", nom="Koné")
    assert (await ok(await client.get(ESPACE, headers=binta)))["campagnes"][0]["plans"] == []
    assert (await _choisir(client, binta, multiple, 2)).status_code == 409


async def test_le_releve_du_benevole(app: FastAPI, client: AsyncClient) -> None:
    ca, contenu = await _decor(client)
    awa, _ = await benevole(client, 10, [ca["reference"]])
    binta, _ = await benevole(client, 11, [ca["reference"]], prenom="Binta", nom="Koné")
    offres = [offre(contenu), offre(contenu, "whatsapp", "statut")]
    plan_ = await plan(client, ca["reference"], offres, mode_choix="multiple", max_choix=2)
    await ok(await _choisir(client, awa, plan_, 0, 1), 201)
    await ok(await _choisir(client, binta, plan_, 0), 201)
    facebook, whatsapp = await _missions(client, awa)
    (de_binta,) = await _missions(client, binta)

    refus = [
        _releve(facebook, publie_le="2026-11-30T08:00:00Z"),  # pas le jour du plan
        _releve(facebook, observe_le=f"{JOUR}T07:00:00Z"),  # observé avant publication
        _releve(facebook, observe_le=f"{JOUR}T18:00:00Z"),  # dans le futur (il est midi)
        _releve(facebook, lien_publication="https://tiktok.com/@awa/video/1"),  # autre réseau
        _releve(facebook, lien_publication="http://facebook.com/awa/posts/1"),
        _releve(facebook, lien_publication="https://facebook.com/login?next=x"),
        _releve(facebook, lien_publication="https://facebook.com/p/1?token=abc"),
        _releve(facebook, mesures={"vues": 3}),  # jamais de 0 à 4
        _releve(facebook, mesures={"vues": 0}),
        _releve(facebook, mesures={"abonnes": 900}),  # compteur inconnu
        _releve(facebook, mesures={"vues_engagees": 50}),  # pas pour ce format
        _releve(facebook, mesures={"vues": "beaucoup"}),
        {**_releve(facebook), "commentaire": "Une amie m'a parlé de son test"},  # champ en trop
    ]
    for corps in refus:
        reponse = await _declarer(client, awa, corps)
        assert reponse.status_code == 422, corps
    assert (await _declarer(client, binta, _releve(facebook))).status_code == 404  # pas sa mission
    assert (await _declarer(client, awa, _releve(facebook, revision=3))).status_code == 409

    releve = await ok(await _declarer(client, awa, _releve(facebook)))
    assert releve["statut"] == "soumis" and releve["revision"] == 1 and "approuve" not in releve
    # Les compteurs sont cumulatifs : le nouveau relevé remplace l'ancien, sur la même publication.
    suite = _releve(
        facebook,
        1,
        observe_le=f"{JOUR}T11:30:00Z",
        mesures={"vues": 300, "reactions": "moins de 5"},
    )
    assert (await _declarer(client, awa, {**suite, "revision_attendue": 0})).status_code == 409
    autre_publication = {**suite, "lien_publication": "https://facebook.com/awa/posts/999"}
    assert (await _declarer(client, awa, autre_publication)).status_code == 422
    assert (
        await _declarer(client, awa, {**suite, "publie_le": f"{JOUR}T09:00:00Z"})
    ).status_code == 422
    assert (
        await _declarer(client, awa, {**suite, "observe_le": f"{JOUR}T09:00:00Z"})
    ).status_code == 422
    releve = await ok(await _declarer(client, awa, suite))
    assert releve["revision"] == 2 and releve["mesures"] == {"vues": 300, "reactions": "moins de 5"}

    # La même publication, écrite autrement, ne se compte pas deux fois.
    meme = _releve(
        de_binta, lien_publication="https://m.facebook.com/awa/posts/123/?utm_source=wa&fbclid=x"
    )
    doublon = await _declarer(client, binta, meme)
    assert doublon.status_code == 409 and "déjà déclarée" in doublon.json()["detail"]
    await ok(
        await _declarer(client, binta, _releve(de_binta, lien_publication="", mesures={"vues": 80}))
    )

    # WhatsApp : pas de lien, un seul compteur.
    sans_lien = _releve(whatsapp, lien_publication="", mesures={"vues": "moins de 5"})
    assert (await ok(await _declarer(client, awa, sans_lien)))["lien_publication"] == ""
    trop = _releve(whatsapp, 1, lien_publication="", mesures={"vues": 9, "partages": 9})
    assert (await _declarer(client, awa, trop)).status_code == 422

    mienne = next(m for m in await _missions(client, awa) if m["id"] == facebook["id"])
    assert mienne["releve"]["mesures"]["vues"] == 300
    async with app.state.sessions() as session:
        stockees = (await session.execute(text("SELECT mesures FROM releves_digitaux"))).scalars()
        valeurs = [v for mesures in stockees for v in mesures.values()]
        # En base aussi : un entier d'au moins 5, ou le libellé « moins de 5 », jamais 0 à 4.
        assert valeurs and all(
            v == "moins de 5" or (isinstance(v, int) and v >= 5) for v in valeurs
        )
    assert (await journal(app)).count("digital.releve") == 4


async def test_relecture_et_synthese(client: AsyncClient) -> None:
    ca, contenu = await _decor(client)
    reference = ca["reference"]
    plan_ = await plan(client, reference, [offre(contenu)])
    comptes = []
    for numero, (prenom, vues_) in enumerate(
        (("Awa", 120), ("Binta", 80), ("Carine", "moins de 5"))
    ):
        entetes, _ = await benevole(client, 10 + numero, [reference], prenom=prenom, nom="Koné")
        await ok(await _choisir(client, entetes, plan_, 0), 201)
        (mission,) = await _missions(client, entetes)
        lien = f"https://facebook.com/{prenom.lower()}/posts/1"
        corps = _releve(mission, lien_publication=lien, mesures={"vues": vues_})
        comptes.append((entetes, mission, await ok(await _declarer(client, entetes, corps))))
    tiktok = {"reseau": "tiktok", "format": "video", "mesure": "vues", "cible": 1000}
    objectifs = {"objectifs": [
        {"reseau": "facebook", "format": "publication", "mesure": "vues", "cible": 500},
        {**tiktok, "source": "approuve"},
    ]}  # fmt: skip
    url = f"{API}/campagnes/{reference}/digital"
    await ok(await client.put(f"{url}/objectifs", json=objectifs, headers=PROPRIETAIRE))
    inconnu = {"objectifs": [{"reseau": "whatsapp", "format": "statut", "mesure": "clics"}]}
    assert (
        await client.put(f"{url}/objectifs", json=inconnu, headers=PROPRIETAIRE)
    ).status_code == 422

    async def ligne(mesure: str = "vues", reseau: str = "facebook") -> dict[str, Any]:
        synthese = (await ok(await client.get(url, headers=PROPRIETAIRE)))["synthese"]
        return next(x for x in synthese["lignes"] if (x["reseau"], x["mesure"]) == (reseau, mesure))

    vues_ = await ligne()
    # Un « moins de 5 » dans la somme : pas de total exact, seulement un minimum connu.
    assert vues_["declare"] == {
        "valeur": None, "minimum_connu": 200, "petits": 1, "non_mesures": 0, "parts": 3,
        "exact": False, "affichage": "Total exact indisponible",
    }  # fmt: skip
    assert vues_["relu"]["affichage"] == "Non mesuré" and vues_["cible"] == 500
    assert (await ligne("reactions"))["declare"]["affichage"] == "Non mesuré"
    assert (await ligne(reseau="tiktok"))["source_cible"] == "approuve"

    a_relire = await ok(
        await client.get(f"{url}/releves?statut=soumis&limite=2", headers=PROPRIETAIRE)
    )
    assert len(a_relire["releves"]) == 2 and a_relire["suivant"]
    assert a_relire["releves"][0]["benevole"] == "Awa Koné"
    (awa, mission_awa, releve_awa), (_, _, releve_binta), (_, _, releve_carine) = comptes
    assert (await _relire(client, releve_awa, "relu", "incoherent")).status_code == 422
    assert (await _relire(client, {**releve_awa, "revision": 9})).status_code == 409
    relu = await ok(await _relire(client, releve_awa))
    assert relu["statut"] == "relu" and relu["approuve"]["mesures"] == {"vues": 120}
    assert (await _relire(client, relu)).status_code == 409  # déjà relu
    await ok(await _relire(client, releve_binta))
    rejete = await ok(await _relire(client, releve_carine, "rejete"))
    assert rejete["libelle_statut"] == "Non retenu" and rejete["approuve"] is None
    assert (await ligne())["relu"] == {
        "valeur": 200, "minimum_connu": 200, "petits": 0, "non_mesures": 0, "parts": 2,
        "exact": True, "affichage": "200",
    }  # fmt: skip

    # Une nouvelle déclaration ne remplace pas ce qui a été relu tant qu'elle n'est pas relue.
    plus = _releve(mission_awa, relu["revision"], lien_publication="https://facebook.com/awa/posts/1",
                   observe_le=f"{JOUR}T11:00:00Z", mesures={"vues": 500})  # fmt: skip
    nouveau = await ok(await _declarer(client, awa, plus))
    assert nouveau["statut"] == "soumis"
    vues_ = await ligne()
    assert vues_["declare"]["minimum_connu"] == 580 and vues_["relu"]["valeur"] == 200
    await ok(await _relire(client, nouveau))
    assert (await ligne())["relu"]["valeur"] == 580
    missions = (await ok(await client.get(url, headers=PROPRIETAIRE)))["synthese"]["missions"]
    assert missions == {
        "choisies": 3, "annulees": 0, "declarees": 2, "a_relire": 0, "relues": 2, "non_retenues": 1,
    }  # fmt: skip

    # Une déclaration non retenue ne compte plus dans le « déclaré » (celle de Carine), et ne
    # retire pas ce qui avait été relu avant elle pour la même publication (celle d'Awa).
    relu_awa = (await ok(await client.get(f"{url}/releves?statut=relu", headers=PROPRIETAIRE)))[
        "releves"
    ]
    relu_awa = next(r for r in relu_awa if r["benevole"] == "Awa Koné")
    trop = _releve(
        mission_awa,
        relu_awa["revision"],
        lien_publication="https://facebook.com/awa/posts/1",
        observe_le=f"{JOUR}T11:30:00Z",
        mesures={"vues": 90000},
    )
    ecarte = await ok(await _relire(client, await ok(await _declarer(client, awa, trop)), "rejete"))
    assert ecarte["statut"] == "rejete" and ecarte["approuve"]["mesures"] == {"vues": 500}
    vues_ = await ligne()
    assert vues_["declare"]["valeur"] == vues_["relu"]["valeur"] == 580
    assert vues_["declare"]["parts"] == 2 and vues_["declare"]["exact"]

    # Le bénévole ne relit pas, la direction limitée à une autre campagne non plus.
    assert (
        await client.post(
            f"{API}/releves-digitaux/{relu['id']}/revue",
            json={"decision": "relu", "motif": "declaration_confirmee", "revision_attendue": 1},
            headers=awa,
        )
    ).status_code == 403
    autre = await campagne(client, nom="Autre campagne")
    ailleurs = compte(40, "Direction d'ailleurs")
    await habiliter(client, ailleurs, "direction", campagnes=[autre["reference"]])
    assert (await _relire(client, nouveau)).status_code == 409
    hors = await client.post(
        f"{API}/releves-digitaux/{relu['id']}/revue",
        json={"decision": "relu", "motif": "declaration_confirmee", "revision_attendue": 1},
        headers=ailleurs,
    )
    assert hors.status_code == 404


async def test_le_partenaire_ne_recoit_que_le_relu(client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client, portail_partenaire=True))
    reference = ca["reference"]
    contenu = await contenu_valide(client, reference)
    plan_ = await plan(client, reference, [offre(contenu)])
    awa, _ = await benevole(client, 10, [reference])
    await ok(await _choisir(client, awa, plan_, 0), 201)
    (mission,) = await _missions(client, awa)
    releve = await ok(await _declarer(client, awa, _releve(mission)))
    structure = await ok(
        await client.post(
            f"{API}/structures", json={"nom": "Fondation Santé"}, headers=PROPRIETAIRE
        ),
        201,
    )
    fondation = compte(20, "Fondation")
    await habiliter(
        client, fondation, "partenaire", campagnes=[reference], structure_id=structure["id"]
    )

    avant = await ok(await client.get(f"{API}/espace-partenaire", headers=fondation))
    assert avant["campagnes"][0]["digital"] == []  # déclaré, pas encore relu : rien
    await ok(await _relire(client, releve))
    apres = await ok(await client.get(f"{API}/espace-partenaire", headers=fondation))
    digital = apres["campagnes"][0]["digital"]
    assert {(d["libelle"], d["relu"]["affichage"]) for d in digital if d["relu"]["valeur"]} == {
        ("Vues", "120"),
        ("Réactions / mentions J'aime", "14"),
    }
    texte = str(apres)
    assert "facebook.com" not in texte and "Diallo" not in texte and "declare" not in texte


async def test_un_jour_passe_ne_se_choisit_plus(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ca, contenu = await _decor(client)
    awa, _ = await benevole(client, 10, [ca["reference"]])
    hier = await plan(client, ca["reference"], [offre(contenu)])
    aujourdhui = await plan(client, ca["reference"], [offre(contenu)], jour=LENDEMAIN)
    # Le lendemain : le plan de la veille n'est plus proposé, ni choisissable.
    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2026, 12, 2, 9, 0, tzinfo=UTC))
    espace = await ok(await client.get(ESPACE, headers=awa))
    proposes = [p["jour"] for c in espace["campagnes"] for p in c["plans"] if p["ouvert"]]
    assert proposes == [LENDEMAIN]
    refus = await _choisir(client, awa, hier, 0)
    assert refus.status_code == 409 and "jour est passé" in refus.json()["detail"]
    await ok(await _choisir(client, awa, aujourdhui, 0), 201)


async def test_un_telephone_un_peu_en_avance(client: AsyncClient) -> None:
    ca, contenu = await _decor(client)
    awa, _ = await benevole(client, 10, [ca["reference"]])
    plan_ = await plan(client, ca["reference"], [offre(contenu)])
    await ok(await _choisir(client, awa, plan_, 0), 201)
    (mission,) = await _missions(client, awa)
    # Il est midi au serveur ; le téléphone indique 12 h 15 : refusé, avec la consigne.
    loin = await _declarer(client, awa, _releve(mission, observe_le=f"{JOUR}T12:15:00Z"))
    assert loin.status_code == 422 and "heure de votre téléphone" in loin.text
    # Le téléphone indique 12 h 07 (publié à 12 h 05) : accepté, ramené à l'heure du serveur.
    proche = _releve(mission, publie_le=f"{JOUR}T12:05:00Z", observe_le=f"{JOUR}T12:07:00Z")
    releve = await ok(await _declarer(client, awa, proche))
    assert releve["observe_le"].startswith(f"{JOUR}T12:00") and releve["publie_le"].startswith(
        f"{JOUR}T12:00"
    )


async def test_j_ai_publie_sans_compteur(client: AsyncClient) -> None:
    """« J'ai publié » d'un seul geste : la publication compte, les compteurs viennent après."""
    ca, contenu = await _decor(client)
    awa, _ = await benevole(client, 10, [ca["reference"]])
    plan_ = await plan(client, ca["reference"], [offre(contenu)])
    await ok(await _choisir(client, awa, plan_, 0), 201)
    (mission,) = await _missions(client, awa)
    publie = _releve(
        mission,
        publie_le=f"{JOUR}T11:00:00Z",
        observe_le=f"{JOUR}T11:00:00Z",
        lien_publication="",
        mesures={},
    )
    releve = await ok(await _declarer(client, awa, publie))
    assert releve["statut"] == "soumis" and releve["mesures"] == {}
    (mission,) = await _missions(client, awa)
    assert mission["releve"]["revision"] == 1

    # La direction voit une publication de plus ; aucun total n'est inventé.
    url = f"{API}/campagnes/{ca['reference']}/digital"
    synthese = (await ok(await client.get(url, headers=PROPRIETAIRE)))["synthese"]
    vues = next(x for x in synthese["lignes"] if x["mesure"] == "vues")
    assert vues["declare"]["parts"] == 1 and vues["declare"]["valeur"] is None

    # Plus tard, la bénévole ajoute ses compteurs à la même publication.
    suite = _releve(
        mission,
        1,
        publie_le=f"{JOUR}T11:00:00Z",
        observe_le=f"{JOUR}T11:45:00Z",
        mesures={"vues": 40},
    )
    assert (await ok(await _declarer(client, awa, suite)))["mesures"] == {"vues": 40}


async def test_publications_du_jour(client: AsyncClient) -> None:
    """L'équipe voit qui a publié, qui a choisi sans publier, qui n'a rien pris aujourd'hui."""
    ca, contenu = await _decor(client)
    reference = ca["reference"]
    awa, _ = await benevole(client, 10, [reference])
    binta, _ = await benevole(client, 11, [reference], prenom="Binta", nom="Koné")
    await benevole(client, 12, [reference], prenom="Carine", nom="Traoré")
    plan_ = await plan(client, reference, [offre(contenu)])
    for entetes in (awa, binta):
        await ok(await _choisir(client, entetes, plan_, 0), 201)
    (mission,) = await _missions(client, awa)
    publie = _releve(mission, lien_publication="", mesures={})
    await ok(await _declarer(client, awa, {**publie, "observe_le": f"{JOUR}T08:00:00Z"}))

    url = f"{API}/campagnes/{reference}/publications-du-jour"
    mariam = compte(2, "Mariam")
    await habiliter(client, mariam, "responsable_benevoles", campagnes=[reference])
    jour = await ok(await client.get(url, headers=mariam))
    assert jour["jour"] == JOUR and jour["plan_publie"] is True
    assert (jour["publie"], jour["choisi"], jour["rien"]) == (1, 1, 1)
    etats = {b["nom"]: b["etat"] for b in jour["benevoles"]}
    assert etats == {"Awa Diallo": "publie", "Binta Koné": "choisi", "Carine Traoré": "rien"}
    assert set(jour["benevoles"][0]) == {
        "id", "nom", "telephone", "zone", "equipe", "etat", "titre", "publie_le"
    }  # fmt: skip

    # Un bénévole ne voit pas les autres ; une autre campagne n'est pas couverte.
    assert (await client.get(url, headers=awa)).status_code == 403
    autre = await lancer(client, await campagne(client, nom="Autre campagne"))
    loin = await client.get(
        f"{API}/campagnes/{autre['reference']}/publications-du-jour", headers=mariam
    )
    assert loin.status_code in (403, 404)


async def test_le_compte_rendu_du_releve(app: FastAPI, client: AsyncClient) -> None:
    ca, contenu = await _decor(client)
    awa, _ = await benevole(client, 10, [ca["reference"]])
    plan_ = await plan(client, ca["reference"], [offre(contenu)])
    await ok(await _choisir(client, awa, plan_, 0), 201)
    (mission,) = await _missions(client, awa)

    assert (
        await _declarer(client, awa, _releve(mission, compte_rendu="x" * 201))
    ).status_code == 422
    sans = await ok(await _declarer(client, awa, _releve(mission)))
    assert sans["compte_rendu"] == ""
    mots = "Beaucoup de questions sur le lieu du stand ; deux partages dans un groupe du quartier."
    releve = await ok(
        await _declarer(
            client,
            awa,
            _releve(mission, 1, observe_le=f"{JOUR}T11:00:00Z", compte_rendu=f"  {mots}  "),
        )
    )
    assert releve["compte_rendu"] == mots
    # Le bénévole le relit dans son espace, la direction le lit à la relecture.
    assert (await _missions(client, awa))[0]["releve"]["compte_rendu"] == mots
    url = f"{API}/campagnes/{ca['reference']}/digital/releves?statut=soumis"
    (a_relire,) = (await ok(await client.get(url, headers=PROPRIETAIRE)))["releves"]
    assert a_relire["compte_rendu"] == mots
    # Le journal dit qu'un relevé a été déclaré, jamais ce qu'il raconte.
    async with app.state.sessions() as session:
        details = (await session.execute(text("SELECT details::text FROM journal_audit"))).scalars()
        assert all("questions" not in d for d in details)


async def test_plan_programme_ouvre_et_ferme_a_l_heure(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ca, contenu = await _decor(client)
    reference = ca["reference"]
    entetes, _ = await benevole(client, 11, [reference])
    refus = [
        {"ouvre_le": f"{JOUR}T18:00:00Z", "ferme_le": f"{JOUR}T14:00:00Z"},  # ferme avant d'ouvrir
        {"ouvre_le": f"{LENDEMAIN}T08:00:00Z"},  # ouvre après son jour
        {"ferme_le": "2026-11-30T20:00:00Z"},  # ferme avant son jour
    ]
    for corps in refus:
        await plan(client, reference, [offre(contenu)], attendu=422, **corps)

    # Il est midi : le plan ouvre à 14 h et ferme à 20 h.
    programme = await plan(
        client,
        reference,
        [offre(contenu)],
        ouvre_le=f"{JOUR}T14:00:00Z",
        ferme_le=f"{JOUR}T20:00:00Z",
    )
    assert programme["etat"] == "programme" and programme["libelle_etat"] == "Programmé"
    espace = await ok(await client.get(ESPACE, headers=entetes))
    assert espace["campagnes"][0]["plans"] == []  # caché jusqu'à son ouverture
    trop_tot = await _choisir(client, entetes, programme, 0)
    assert trop_tot.status_code == 409 and "14:00" in trop_tot.json()["detail"]

    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2026, 12, 1, 15, 0, tzinfo=UTC))
    espace = await ok(await client.get(ESPACE, headers=entetes))
    assert espace["campagnes"][0]["plans"][0]["etat"] == "ouvert"
    assert (await _choisir(client, entetes, programme, 0)).status_code == 201

    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2026, 12, 1, 20, 0, tzinfo=UTC))
    autre, _ = await benevole(client, 12, [reference], prenom="Fanta", telephone="76 00 00 12")
    trop_tard = await _choisir(client, autre, programme, 0)
    assert trop_tard.status_code == 409 and "fermés" in trop_tard.json()["detail"]
    # Celui qui a choisi garde sa mission, et peut toujours déclarer sa publication.
    assert len(await _missions(client, entetes)) == 1


async def test_sans_heure_choisie_la_mission_ferme_a_22_h(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ca, contenu = await _decor(client)
    reference = ca["reference"]
    awa, _ = await benevole(client, 11, [reference])

    def il_est(heure: int, minute: int = 0) -> None:
        instant = datetime(2026, 12, 1, heure, minute, tzinfo=UTC)
        monkeypatch.setattr(horloge, "maintenant", lambda: instant)

    # Publiée à midi, sans heure : ouverte tout de suite, elle ne prend plus de choix à 22 h.
    plan_ = await plan(client, reference, [offre(contenu)])
    assert plan_["ferme_le"] is None and plan_["fermeture"].startswith("2026-12-01T22:00")
    assert plan_["etat"] == "ouvert"
    il_est(21, 59)
    assert (await _choisir(client, awa, plan_, 0)).status_code == 201
    il_est(22)
    fanta, _ = await benevole(client, 12, [reference], prenom="Fanta", telephone="76 00 00 12")
    trop_tard = await _choisir(client, fanta, plan_, 0)
    assert trop_tard.status_code == 409 and "fermés depuis le 01/12 à 22:00" in trop_tard.text
    espace = await ok(await client.get(ESPACE, headers=fanta))
    assert espace["campagnes"][0]["plans"] == []  # plus rien à prendre ce soir
    # Awa, qui a choisi à temps, publie dans la soirée et garde jusqu'au lendemain 10 h.
    (mission,) = await _missions(client, awa)
    assert mission["rapports_ouverts"] and mission["rapports_jusquau"].startswith(
        "2026-12-02T10:00"
    )

    # Après 22 h, une mission publiée pour le jour même se fermerait aussitôt : refusée, sauf
    # avec une heure de fermeture. De même une ouverture programmée à 22 h ou après.
    il_est(22, 30)
    tiktok = [offre(contenu, "tiktok", "video")]
    refus = await plan(client, reference, tiktok, attendu=422)
    assert "plus de 22 h" in refus["detail"]
    tardive = await plan(client, reference, tiktok, ferme_le=f"{JOUR}T23:30:00Z")
    assert tardive["etat"] == "ouvert" and tardive["fermeture"].startswith("2026-12-01T23:30")
    il_est(12)
    instagram = [offre(contenu, "instagram", "reel")]
    refus = await plan(client, reference, instagram, attendu=422, ouvre_le=f"{JOUR}T22:00:00Z")
    assert "22 h" in refus["detail"]
    await plan(client, reference, instagram, ouvre_le=f"{JOUR}T21:00:00Z")


async def test_une_campagne_en_pause_ne_donne_plus_de_mission(client: AsyncClient) -> None:
    ca, contenu = await _decor(client)
    reference = ca["reference"]
    entetes, _ = await benevole(client, 11, [reference])
    plan_ = await plan(client, reference, [offre(contenu)])
    ca = await ok(await client.get(f"{API}/campagnes/{reference}", headers=PROPRIETAIRE))
    pause = await client.post(
        f"{API}/campagnes/{reference}/cycle",
        headers=PROPRIETAIRE,
        json={"cycle": "en_pause", "revision_attendue": ca["revision"]},
    )
    assert pause.status_code == 200
    espace = await ok(await client.get(ESPACE, headers=entetes))
    assert espace["campagnes"][0]["en_pause"] is True
    assert espace["campagnes"][0]["plans"] == []
    refus = await _choisir(client, entetes, plan_, 0)
    assert refus.status_code == 409 and "pause" in refus.json()["detail"]


async def test_la_preuve_s_envoie_tant_que_les_rapports_sont_ouverts(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ca, contenu = await _decor(client)
    awa, _ = await benevole(client, 10, [ca["reference"]])
    plan_ = await plan(client, ca["reference"], [offre(contenu)])
    assert plan_["rapports_choisis"] is None
    assert plan_["rapports_jusquau"].startswith("2026-12-02T10:00")  # le lendemain à 10 h
    await ok(await _choisir(client, awa, plan_, 0), 201)

    def il_est(jour: int, heure: int, minute: int = 0) -> None:
        instant = datetime(2026, 12, jour, heure, minute, tzinfo=UTC)
        monkeypatch.setattr(horloge, "maintenant", lambda: instant)

    # Le lendemain matin, avant 10 h : la mission est encore là, la preuve aussi, pour une
    # publication faite la veille au soir.
    il_est(2, 9)
    (mission,) = await _missions(client, awa)
    assert mission["rapports_ouverts"] and mission["rapports_jusquau"].startswith("2026-12-02")
    avant = _releve(mission, publie_le="2026-11-30T21:00:00Z", observe_le="2026-12-02T08:30:00Z")
    assert (await _declarer(client, awa, avant)).status_code == 422  # avant le jour prévu
    tard = _releve(mission, publie_le="2026-12-01T21:30:00Z", observe_le="2026-12-02T08:30:00Z")
    releve = await ok(await _declarer(client, awa, tard))

    # À 10 h passées, juste quand s'ouvre la mission suivante : refusé, avec l'heure et la
    # marche à suivre.
    il_est(2, 10, 1)
    (mission,) = await _missions(client, awa)
    assert not mission["rapports_ouverts"]
    suite = {**tard, "observe_le": "2026-12-02T10:00:00Z", "revision_attendue": 1}
    ferme = await _declarer(client, awa, suite)
    assert ferme.status_code == 409 and "fermés depuis le 02/12 à 10:00" in ferme.text
    capture = await client.post(
        f"{ESPACE}/releves/{releve['id']}/capture",
        headers=awa,
        files={"fichier": ("capture.png", b"\x89PNG\r\n", "image/png")},
    )
    assert capture.status_code == 409

    # La direction prolonge les rapports : la preuve repasse, et la mission reste à l'écran
    # du bénévole même au-delà des jours récents.
    corps = {
        "jour": JOUR,
        "statut": "publie",
        "offres": [{**offre(contenu), "id": plan_["offres"][0]["id"]}],
        "rapports_jusquau": "2026-12-20T23:59:00Z",
        "revision_attendue": plan_["revision"],
    }
    url = f"{API}/plans-digitaux/{plan_['id']}"
    trop_tot = {**corps, "rapports_jusquau": "2026-11-30T23:59:00Z"}
    assert (await client.put(url, json=trop_tot, headers=PROPRIETAIRE)).status_code == 422
    prolonge = await ok(await client.put(url, json=corps, headers=PROPRIETAIRE))
    assert prolonge["rapports_choisis"].startswith("2026-12-20")
    await ok(await _declarer(client, awa, suite))
    # Une heure choisie se garde telle quelle : « jusqu'au 3 à 10 h » n'est pas « jusqu'au soir ».
    precis = {**corps, "rapports_jusquau": "2026-12-03T10:00:00Z", "revision_attendue": 2}
    precis = await ok(await client.put(url, json=precis, headers=PROPRIETAIRE))
    assert precis["rapports_jusquau"].startswith("2026-12-03T10:00")
    await ok(await client.put(url, json={**corps, "revision_attendue": 3}, headers=PROPRIETAIRE))
    il_est(15, 9)
    (mission,) = await _missions(client, awa)
    assert mission["rapports_ouverts"]


def test_une_fermeture_tardive_repousse_la_fin_des_rapports() -> None:
    # Sans heure choisie : rapports jusqu'au lendemain du dernier jour, à 10 h.
    p = PlanDigital(jour=date(2026, 12, 1), statut="publie")
    assert vues.fin_des_rapports(p) == datetime(2026, 12, 2, 10, tzinfo=UTC)
    # Une fermeture choisie le même jour ne change rien.
    p.ferme_le = datetime(2026, 12, 1, 18, tzinfo=UTC)
    assert vues.fin_des_rapports(p) == datetime(2026, 12, 2, 10, tzinfo=UTC)
    # Une fermeture choisie le lendemain à midi : les choix restent ouverts après 10 h, donc les
    # rapports aussi, jusqu'au surlendemain à 10 h.
    p.ferme_le = datetime(2026, 12, 2, 12, tzinfo=UTC)
    assert vues.fin_des_rapports(p) == datetime(2026, 12, 3, 10, tzinfo=UTC)
    assert vues.fin_des_rapports(p) > vues.fermeture(p)
    # Une limite choisie l'emporte toujours.
    p.rapports_jusquau = datetime(2026, 12, 2, 11, tzinfo=UTC)
    assert vues.fin_des_rapports(p) == datetime(2026, 12, 2, 11, tzinfo=UTC)
