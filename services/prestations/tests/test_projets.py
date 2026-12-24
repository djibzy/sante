"""Le studio jusqu'au bout : offre, accord daté, calendrier validé par la structure, bilan."""

from datetime import timedelta
from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient

from prestations.conservation import conserver

from .aides import TERRAIN, appel, journal
from .conftest import Horloge

PROJET = "/admin/studio/projets/ST-101"
TEXTE = {"prevue_le": "2026-12-05", "canal": "facebook", "texte": "Dépistage samedi, 8 h à 16 h"}


async def offre(client: AsyncClient, **autres: Any) -> str:
    """Une demande et son offre envoyée ; renvoie la clé du lien."""
    demande = {
        "service": "gestion_pages",
        "structure": "Clinique du Fleuve",
        "type_structure": "clinique",
        "contact": "Dr Keïta",
        "telephone": "76 12 34 56",
        "quartier": "Bamako",
    }
    recue = await appel(client, "POST", "/demandes", demande, attendu=201, entetes=None)
    corps = {
        "demande_reference": recue["reference"],
        "offre": "Deux publications par semaine.",
        "montant": 75_000,
        **autres,
    }
    projet = await appel(client, "POST", "/admin/studio/projets", corps, attendu=201)
    assert (projet["statut"], projet["libelle_forme"]) == ("brouillon", "Forfait mensuel")
    await appel(client, "POST", "/admin/studio/projets", corps, attendu=409)
    lien = await appel(client, "POST", f"/admin/studio/projets/{projet['reference']}/envoi")
    return str(lien["lien"]).split("cle=")[1]


async def test_de_l_offre_au_bilan(app: FastAPI, client: AsyncClient, horloge: Horloge) -> None:
    cle = await offre(client)
    await appel(client, "POST", f"{PROJET}/publications", TEXTE, attendu=409)  # pas encore d'accord
    vue = await appel(client, "GET", "/projet/ST-101", entetes=None, cle=cle)
    assert vue["montant"] == 75_000 and "telephone" not in vue
    await appel(client, "GET", "/projet/ST-101", entetes=None, attendu=404, cle="fausse")

    # Offre retouchée : la structure ne peut pas accepter l'ancien texte.
    await appel(client, "PATCH", PROJET, {"montant": 80_000})
    oui = {"accepte": True, "nom": "Dr Keïta, directeur"}
    await appel(client, "POST", "/projet/ST-101/reponse", oui, entetes=None, attendu=409, cle=cle)
    cle = (await appel(client, "POST", f"{PROJET}/envoi"))["lien"].split("cle=")[1]
    acceptee = await appel(client, "POST", "/projet/ST-101/reponse", oui, entetes=None, cle=cle)
    assert (acceptee["statut"], acceptee["reponse_par"]) == ("acceptee", "Dr Keïta, directeur")
    assert acceptee["reponse_le"].startswith("2026-11-16")
    await appel(client, "POST", "/projet/ST-101/reponse", oui, entetes=None, attendu=409, cle=cle)
    await appel(client, "PATCH", PROJET, {"montant": 1}, attendu=409)
    demande = await appel(client, "GET", "/admin/demandes/DE-101")
    assert (demande["statut"], demande["projet_reference"]) == ("signee", "ST-101")

    # Rien ne se publie sans l'accord sur ce texte précis.
    projet = await appel(client, "POST", f"{PROJET}/publications", TEXTE, attendu=201)
    publication = projet["publications"][0]
    chemin = f"{PROJET}/publications/{publication['id']}"
    await appel(client, "POST", f"{chemin}/publiee", attendu=409)
    assert (await appel(client, "POST", f"{PROJET}/accords"))["nombre"] == 1
    decision = f"/projet/ST-101/publications/{publication['id']}/decision"
    accord = {"valide": True, "nom": "Dr Keïta", "version": publication["version"]}
    projet = await appel(client, "PUT", chemin, {**TEXTE, "texte": "Dépistage dimanche"})
    perime = await appel(client, "POST", decision, accord, entetes=None, attendu=409, cle=cle)
    assert "vient de changer" in perime["detail"]
    version = projet["publications"][0]["version"]
    revoir = {"valide": False, "nom": "Dr Keïta", "version": version}
    await appel(client, "POST", decision, revoir, entetes=None, attendu=422, cle=cle)
    revoir["remarque"] = "C'est samedi"
    vue = await appel(client, "POST", decision, revoir, entetes=None, cle=cle)
    assert vue["publications"][0]["statut"] == "a_revoir"
    projet = await appel(client, "PUT", chemin, TEXTE)
    accord["version"] = projet["publications"][0]["version"]
    await appel(client, "POST", decision, accord, entetes=None, cle=cle)
    projet = await appel(client, "POST", f"{chemin}/publiee")
    assert projet["publications"][0]["publiee_le"] == "2026-11-16"
    await appel(client, "DELETE", chemin, attendu=409)

    bilan = {"abonnes": 1_200, "messages_recus": 14, "commentaire": "Bon mois"}
    await appel(client, "PUT", f"{PROJET}/bilans/2026-11", {"abonnes": 1})
    await appel(client, "PUT", f"{PROJET}/bilans/2026-11", bilan)
    vue = await appel(client, "GET", "/projet/ST-101", entetes=None, cle=cle)
    assert [(b["publications"], b["abonnes"]) for b in vue["bilans"]] == [(1, 1_200)]
    await appel(client, "POST", f"{PROJET}/fin")
    await appel(client, "POST", f"{PROJET}/publications", TEXTE, attendu=409)
    assert "studio.publication_faite" in await journal(app)


async def test_offre_refusee_puis_effacee_apres_un_an(
    app: FastAPI, client: AsyncClient, horloge: Horloge
) -> None:
    cle = await offre(client)
    non = {"accepte": False, "nom": "Dr Keïta", "remarque": "Trop cher"}
    vue = await appel(client, "POST", "/projet/ST-101/reponse", non, entetes=None, cle=cle)
    assert vue["statut"] == "refusee"
    liste = await appel(client, "GET", "/admin/studio/projets")
    assert [(p["reference"], p["libelle_statut"]) for p in liste] == [("ST-101", "Refusée")]
    await appel(client, "GET", "/admin/studio/projets", attendu=403, entetes=TERRAIN)
    assert (await conserver(app.state.sessions)).projets == 0
    horloge.instant += timedelta(days=800)
    assert (await conserver(app.state.sessions)).projets == 1


async def test_le_linge_n_a_pas_de_projet_studio(client: AsyncClient) -> None:
    demande = {
        "structure": "Clinique",
        "type_structure": "clinique",
        "contact": "Awa",
        "telephone": "76 12 34 56",
        "quartier": "Bamako",
    }
    recue = await appel(client, "POST", "/demandes", demande, attendu=201, entetes=None)
    corps = {"demande_reference": recue["reference"], "offre": "Une offre complète", "montant": 1}
    await appel(client, "POST", "/admin/studio/projets", corps, attendu=409)
