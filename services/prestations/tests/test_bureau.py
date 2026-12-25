"""Réglages, second code exigé à l'écran, équipe, ce qui attend l'équipe."""

from fastapi import FastAPI
from httpx import AsyncClient

from .aides import GESTION, TERRAIN, appel, contrat, journal, partenaire
from .conftest import Comptes, Horloge, jeton

MEMBRES = "/admin/membres"


async def test_les_reglages(app: FastAPI, client: AsyncClient) -> None:
    app.state.parametres.mentions_legales = "NIF du serveur"
    lus = await appel(client, "GET", "/admin/reglages")
    assert (lus["mentions_legales"], lus["delai_paiement_jours"]) == ("NIF du serveur", 30)
    corps = {"coordonnees": " Bamako ", "mentions_legales": "RCCM 1", "delai_piece_perdue_jours": 7}
    ecrits = await appel(client, "PUT", "/admin/reglages", corps)
    assert (ecrits["coordonnees"], ecrits["mentions_legales"]) == ("Bamako", "RCCM 1")
    await appel(client, "PUT", "/admin/reglages", corps)
    assert (await journal(app)).count("reglages.modifies") == 1  # rien changé, rien noté


async def test_exiger_le_second_code_sans_s_enfermer(app: FastAPI, client: AsyncClient) -> None:
    chemin = "/admin/reglages/second-code"
    refus = await appel(client, "PUT", chemin, {"exige": True}, attendu=409)
    assert "votre propre second code" in refus["detail"]
    protege = jeton(["prestations:admin"], second_facteur=True)
    await appel(client, "PUT", chemin, {"exige": True}, entetes=protege)
    for entetes, ecran in ((GESTION, "/admin/reglages"), (TERRAIN, "/tournee")):
        ferme = await appel(client, "GET", ecran, attendu=403, entetes=entetes)
        assert ferme["detail"]["code"] == "second_facteur_exige"
    await appel(client, "PUT", chemin, {"exige": False}, attendu=403)
    await appel(client, "PUT", chemin, {"exige": False}, entetes=protege)
    await appel(client, "GET", "/tournee", entetes=TERRAIN)


async def test_l_equipe_se_gere_a_l_ecran(
    app: FastAPI, client: AsyncClient, comptes: Comptes
) -> None:
    agent = {"telephone": "76 00 00 11", "role": "prestations:terrain"}
    await appel(client, "POST", MEMBRES, agent, attendu=403, entetes=TERRAIN)
    await appel(client, "POST", MEMBRES, {**agent, "role": "admin"}, attendu=422)
    membre = await appel(client, "POST", MEMBRES, agent, attendu=201)
    assert (membre["nom"], membre["telephone"]) == ("Moussa", "+22376000011")
    await appel(client, "POST", MEMBRES, agent, attendu=201)
    assert len(await appel(client, "GET", MEMBRES)) == 1
    await appel(client, "POST", MEMBRES, {**agent, "telephone": "70000099"}, attendu=404)
    await appel(client, "DELETE", f"{MEMBRES}/{membre['id']}", attendu=204)
    assert comptes.roles[-1] == ("prestations:terrain", True)
    assert await appel(client, "GET", MEMBRES) == []
    comptes.en_panne = True
    await appel(client, "POST", MEMBRES, agent, attendu=503)
    assert (await journal(app)) == ["membre.ajoute", "membre.ajoute", "membre.retire"]


async def test_ce_qui_attend_l_equipe(client: AsyncClient, horloge: Horloge) -> None:
    ct = await contrat(client, formule="forfait", forfait_mensuel=30_000, debut_le="2026-11-01")
    lien = await appel(client, "POST", f"/admin/contrats/{ct['reference']}/lien-de-suivi")
    await appel(
        client,
        "POST",
        f"/contrat/{ct['reference']}/messages",
        {"texte": "Bonjour"},
        attendu=201,
        entetes=None,
        cle=lien["lien"].split("cle=")[1],
    )
    horloge.au(2026, 12, 1)
    await appel(client, "POST", f"/admin/contrats/{ct['reference']}/factures/2026-11", attendu=201)
    horloge.au(2027, 1, 5)
    attend = await appel(client, "GET", "/admin/a-traiter")
    assert attend["messages"] == [
        {"reference": ct["reference"], "structure": "Clinique Pasteur", "nombre": 1}
    ]
    assert (attend["factures_en_retard"], attend["reste_en_retard"]) == (1, 30_000)
    assert not any(p["fait"] for p in attend["ouverture"])

    for nom in ("Pressing A", "Pressing B"):
        await partenaire(client, nom=nom, hygiene_verifiee_le="2026-11-10")
    corps = {"mentions_legales": "RCCM 1", "regle_pieces_perdues": "Remplacée sous 7 jours."}
    await appel(client, "PUT", "/admin/reglages", corps)
    ouverture = (await appel(client, "GET", "/admin/a-traiter"))["ouverture"]
    assert [p["titre"] for p in ouverture if not p["fait"]] == [
        "Le compte SMS",
        "Le second code de l'équipe",
    ]
