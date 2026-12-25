"""Les statistiques d'une chaîne : la direction voit chaque chaîne, un partenaire la sienne
seulement ; les chiffres viennent des relevés, déclarés puis confirmés ; un compte de 0 à 4
s'affiche « moins de 5 », et aucun nom de bénévole n'apparaît."""

from typing import Any

from httpx import AsyncClient

from .aides import (
    API,
    JOUR,
    PROPRIETAIRE,
    benevole,
    campagne,
    compte,
    habiliter,
    lancer,
    nommer_editeur,
    ok,
)

ESPACE = f"{API}/espace-benevole/digital"


def _mission(titre: str) -> dict[str, Any]:
    return {
        "titre": titre,
        "texte_publication": "Le dépistage est gratuit et confidentiel au centre de santé.",
        "reseaux": [{"reseau": "facebook", "format": "publication"}],
        "jour": JOUR,
        "relu_par_professionnel": True,
        "relecteur": "Dr Keïta",
    }


async def _publier_et_declarer(
    client: AsyncClient,
    mission: dict[str, Any],
    entetes: dict[str, str],
    numero: int,
    mesures: dict[str, Any],
) -> dict[str, Any]:
    await ok(
        await client.post(
            f"{ESPACE}/choix",
            headers=entetes,
            json={"plan_id": mission["id"], "offres": [mission["offres"][0]["id"]]},
        ),
        201,
    )
    espace = await ok(await client.get(ESPACE, headers=entetes))
    (affectation,) = [
        m for c in espace["campagnes"] for m in c["missions"] if m["plan_id"] == mission["id"]
    ]
    releve = {
        "affectation_id": affectation["id"],
        "publie_le": f"{JOUR}T08:00:00Z",
        "observe_le": f"{JOUR}T10:00:00Z",
        "lien_publication": f"https://www.facebook.com/b{numero}/posts/{numero}",
        "mesures": mesures,
        "revision_attendue": 0,
    }
    return dict(await ok(await client.post(f"{ESPACE}/releves", json=releve, headers=entetes)))


async def test_les_statistiques_d_une_chaine(client: AsyncClient) -> None:
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    stats = f"{API}/campagnes/{ref}/statistiques"
    structure = await ok(
        await client.post(f"{API}/structures", json={"nom": "Centre Kènèya"}, headers=PROPRIETAIRE),
        201,
    )
    autre = await ok(
        await client.post(f"{API}/structures", json={"nom": "ONG Sigida"}, headers=PROPRIETAIRE),
        201,
    )
    partenaire = compte(40, "Centre Kènèya")
    await habiliter(client, partenaire, "partenaire", campagnes=[ref], structure_id=structure["id"])
    missions = f"{API}/campagnes/{ref}/missions"

    # Une mission de YASAL, une de la chaîne du partenaire (avec l'accord du propriétaire).
    yasal = await ok(
        await client.post(missions, json=_mission("Où se faire dépister"), headers=PROPRIETAIRE),
        201,
    )
    sienne = await ok(
        await client.post(missions, json=_mission("Parlons-en en famille"), headers=partenaire),
        201,
    )
    await ok(
        await client.post(
            f"{API}/plans-digitaux/{sienne['id']}/accord",
            json={"accepte": True, "revision_attendue": sienne["revision"]},
            headers=PROPRIETAIRE,
        )
    )

    # Six bénévoles relaient la mission du partenaire, un seul celle de YASAL.
    for numero in range(6):
        entetes, _ = await benevole(client, 10 + numero, [ref])
        mesures: dict[str, Any] = {"vues": 100 + numero, "reactions": 10, "partages": 5}
        if numero == 5:
            mesures["reactions"] = "moins de 5"
        releve = await _publier_et_declarer(client, sienne, entetes, numero, mesures)
        if numero == 0:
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
    seul, _ = await benevole(client, 30, [ref])
    await _publier_et_declarer(client, yasal, seul, 30, {"vues": 50})

    # Rien de confirmé : « 0 », une publication n'est pas une personne.
    vue = await ok(await client.get(stats, headers=PROPRIETAIRE))
    assert vue["totaux"]["confirmees"] == {"valeur": 0, "affichage": "0"}

    # La direction : la chaîne de YASAL par défaut, et la liste des chaînes de la campagne.
    vue = await ok(await client.get(stats, headers=PROPRIETAIRE))
    assert [c["nom"] for c in vue["chaines"]] == ["YASAL", "Centre Kènèya"]
    assert vue["chaine"]["nom"] == "YASAL" and vue["jours"] == 28
    totaux = vue["totaux"]
    assert totaux["publications"] == {"valeur": None, "affichage": "moins de 5"}
    assert totaux["benevoles"]["affichage"] == "moins de 5"
    assert totaux["vues"]["valeur"] == 50
    assert len(vue["serie"]) == 28 and vue["serie"][-1] == {
        "jour": JOUR,
        "vues": 50,
        "minimum": False,
        "interactions": 0,
    }

    # La chaîne du partenaire : six publications, des totaux minimum à cause d'un « moins de 5 ».
    choix = {"chaine": structure["id"], "jours": 7}
    vue = await ok(await client.get(stats, params=choix, headers=PROPRIETAIRE))
    totaux = vue["totaux"]
    assert totaux["publications"] == {"valeur": 6, "affichage": "6"}
    assert totaux["benevoles"]["valeur"] == 6
    assert totaux["confirmees"]["affichage"] == "moins de 5"
    assert totaux["vues"]["valeur"] == sum(100 + n for n in range(6))
    assert not totaux["interactions"]["exact"]
    assert totaux["interactions"]["minimum_connu"] == 5 * 10 + 6 * 5
    assert [r["nom_reseau"] for r in vue["reseaux"]] == ["Facebook"]
    assert vue["missions"][0]["titre"] == "Parlons-en en famille"
    assert len(vue["serie"]) == 7

    # Le partenaire ne voit que sa chaîne, même s'il en demande une autre.
    vue = await ok(await client.get(stats, params={"chaine": "yasal"}, headers=partenaire))
    assert vue["chaine"]["id"] == structure["id"]
    assert [c["nom"] for c in vue["chaines"]] == ["Centre Kènèya"]

    # Une structure qui n'a rien publié ici, une période inconnue, un bénévole : refusés.
    refus = await client.get(stats, params={"chaine": autre["id"]}, headers=PROPRIETAIRE)
    assert refus.status_code == 404
    assert (await client.get(stats, params={"jours": 3}, headers=PROPRIETAIRE)).status_code == 422
    assert (await client.get(stats, headers=seul)).status_code == 403
