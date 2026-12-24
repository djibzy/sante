"""Saisies rejouées, signatures, pièces manquantes, retour corrigé, recherche d'un bon, message
vraiment parti, étiquettes."""

import base64
from uuid import uuid4

from fastapi import FastAPI
from httpx import AsyncClient

from .aides import (
    LUNDI,
    TERRAIN,
    appel,
    contrat,
    enlever,
    journal,
    lignes,
    partenaire,
    sms,
    tour_complet,
)
from .conftest import Horloge

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 40
SIGNATURE = "data:image/png;base64," + base64.b64encode(PNG).decode()


async def test_une_saisie_envoyee_deux_fois_compte_une_fois(
    app: FastAPI, client: AsyncClient, horloge: Horloge
) -> None:
    pressing = await partenaire(client)
    ct = await contrat(client, partenaire_id=pressing["id"])
    horloge.au(2026, 11, 16, 18)
    enlevement = {
        "contrat_id": ct["id"],
        "jour": "2026-11-16",
        "lignes": lignes(drap=5),
        "remis_par": "Awa",
        "cle": str(uuid4()),
        "fait_le": "2026-11-16T09:30:00Z",
        "signature": SIGNATURE,
    }
    bon = await appel(client, "POST", "/collectes", enlevement, attendu=201, entetes=TERRAIN)
    assert bon["enlevee_le"].startswith("2026-11-16T09:30:00")
    assert bon["signatures"] == ["enlevement"]
    encore = await appel(client, "POST", "/collectes", enlevement, attendu=201, entetes=TERRAIN)
    assert encore["reference"] == bon["reference"]
    assert len(await sms(app)) == 1

    # Recompté entre-temps au bureau : l'ancienne saisie, faite avant, ne l'écrase pas.
    await enlever(client, ct["id"], jour=LUNDI, drap=6)
    ancienne = {**enlevement, "cle": str(uuid4()), "fait_le": "2026-11-16T10:00:00Z"}
    refus = await appel(client, "POST", "/collectes", ancienne, attendu=409, entetes=TERRAIN)
    assert "recompté depuis" in refus["detail"]
    detail = await appel(client, "GET", f"/collectes/{bon['reference']}", entetes=TERRAIN)
    assert detail["pieces_enlevees"] == 6
    assert detail["signatures"] == []  # la signature valait pour l'ancien compte

    depot = {"cle": str(uuid4())}
    retour = {"cle": str(uuid4()), "lignes": lignes(drap=6), "recu_par": "Awa"}
    for etape, corps in (("depot", depot), ("retour", {**retour, "signature": SIGNATURE})):
        for _ in range(2):
            chemin = f"/collectes/{bon['reference']}/{etape}"
            rendu = await appel(client, "POST", chemin, corps, entetes=TERRAIN)
    assert rendu["signatures"] == ["retour"]
    assert (await journal(app)).count("collecte.rendue") == 1
    image = await appel(
        client, "GET", f"/collectes/{bon['reference']}/signatures/retour.png", entetes=TERRAIN
    )
    assert image.content == PNG and image.headers["content-type"] == "image/png"


async def test_saisies_refusees(client: AsyncClient, horloge: Horloge) -> None:
    ct = await contrat(client)
    corps = {"contrat_id": ct["id"], "lignes": lignes(drap=5), "remis_par": "Awa"}
    for faute in (
        {"fait_le": "2026-11-01T09:00:00Z"},  # trop vieux
        {"signature": "data:image/svg+xml;base64,PHN2Zz4="},
        {"signature": "data:image/png;base64,PHN2Zz4="},
    ):
        await appel(client, "POST", "/collectes", {**corps, **faute}, attendu=422, entetes=TERRAIN)
    en_avance = {**corps, "fait_le": "2026-11-16T23:00:00Z"}  # téléphone mal réglé
    bon = await appel(client, "POST", "/collectes", en_avance, attendu=201, entetes=TERRAIN)
    assert bon["enlevee_le"].startswith("2026-11-16T08:")


async def test_une_piece_manquante_se_suit_jusqu_au_reglement(
    app: FastAPI, client: AsyncClient
) -> None:
    pressing = await partenaire(client)
    ct = await contrat(client, partenaire_id=pressing["id"])
    complet = await tour_complet(client, ct["id"], LUNDI, blouse=2)
    bon = await tour_complet(client, ct["id"], LUNDI.replace(day=17), manque=3, drap=10)
    a_regler = await appel(client, "GET", "/admin/collectes", a_regler=True)
    assert [c["reference"] for c in a_regler["elements"]] == [bon] != [complet]
    assert (await appel(client, "GET", "/admin/a-traiter"))["pieces_a_regler"] == 3
    ligne = a_regler["elements"][0]["lignes"][0]["id"]
    chemin = f"/collectes/{bon}/reglements"

    retrouvee = {"ligne_id": ligne, "issue": "retrouvee", "quantite": 2}
    vue = await appel(client, "POST", chemin, retrouvee, attendu=201, entetes=TERRAIN)
    assert (vue["pieces_manquantes"], vue["pieces_a_regler"]) == (3, 1)
    await appel(client, "POST", chemin, retrouvee, attendu=422, entetes=TERRAIN)  # il en reste 1
    rembourse = {"ligne_id": ligne, "issue": "remboursee", "quantite": 1}
    await appel(client, "POST", chemin, rembourse, attendu=422)  # sans montant
    rembourse["montant"] = 6_000
    await appel(client, "POST", chemin, rembourse, attendu=403, entetes=TERRAIN)
    await appel(client, "POST", chemin, rembourse, attendu=201)
    assert (await appel(client, "GET", "/admin/collectes", a_regler=True))["total"] == 0
    montants = [r["montant"] for r in await appel(client, "GET", chemin)]
    assert montants == [None, 6_000]
    assert [r["montant"] for r in await appel(client, "GET", chemin, entetes=TERRAIN)] == [None] * 2

    note = (await appel(client, "GET", chemin))[1]["id"]
    remis = await appel(client, "DELETE", f"/admin/collectes/{bon}/reglements/{note}")
    assert remis["pieces_a_regler"] == 1
    traces = await journal(app)
    assert traces.count("collecte.manquant_regle") == 2 and "collecte.reglement_retire" in traces


async def test_corriger_un_retour_mal_compte(app: FastAPI, client: AsyncClient) -> None:
    pressing = await partenaire(client)
    ct = await contrat(client, partenaire_id=pressing["id"])
    bon = await tour_complet(client, ct["id"], LUNDI, manque=2, drap=10)
    chemin = f"/admin/collectes/{bon}/correction"
    corps = {"lignes": lignes(drap=9), "motif": "Une pièce sous la pile"}
    await appel(client, "POST", chemin, corps, attendu=403, entetes=TERRAIN)
    await appel(client, "POST", chemin, {**corps, "motif": ""}, attendu=422)
    vue = await appel(client, "POST", chemin, corps)
    assert (vue["pieces_rendues"], vue["pieces_a_regler"]) == (9, 1)
    assert "(comptage corrigé), 9 sur 10" in (await sms(app))[-1].message
    await appel(client, "POST", chemin, corps, attendu=422)  # même compte
    # Une pièce déjà réglée empêche d'effacer le manque sans le dire.
    ligne = vue["lignes"][0]["id"]
    regle = {"ligne_id": ligne, "issue": "remplacee", "quantite": 1}
    await appel(client, "POST", f"/collectes/{bon}/reglements", regle, attendu=201)
    refus = await appel(client, "POST", chemin, {**corps, "lignes": lignes(drap=10)}, attendu=409)
    assert "Retirez d'abord" in refus["detail"]


async def test_chercher_un_bon(client: AsyncClient) -> None:
    pasteur = await contrat(client)
    sourire = await contrat(client, structure="Cabinet Sourire 100%")
    await enlever(client, pasteur["id"], drap=1)
    await enlever(client, sourire["id"], drap=1)

    async def cherche(q: str) -> list[str]:
        page = await appel(client, "GET", "/admin/collectes", q=q)
        return [c["reference"] for c in page["elements"]]

    assert await cherche("BC-1001") == await cherche("1001") == ["BC-1001"]
    assert await cherche("sourire") == await cherche("100%") == ["BC-1002"]
    assert await cherche("BC-9999") == [] and len(await cherche("  ")) == 2


async def test_le_message_est_il_parti(app: FastAPI, client: AsyncClient) -> None:
    ct = await contrat(client)
    bon = (await enlever(client, ct["id"], drap=3))["reference"]
    chemin = f"/collectes/{bon}/message"
    etat = await appel(client, "GET", chemin, entetes=TERRAIN)
    assert etat["etat"] == "non_branche" and "3 draps" in etat["texte"]
    assert etat["whatsapp"].startswith("https://wa.me/22376000001?text=")
    app.state.parametres.sms_fournisseur = "orange"
    assert (await appel(client, "GET", chemin, entetes=TERRAIN))["etat"] == "en_attente"
    async with app.state.sessions() as session:
        notification = (await sms(app))[0]
        notification.etat = "envoyee"
        await session.merge(notification)
        await session.commit()
    assert (await appel(client, "GET", chemin, entetes=TERRAIN))["etat"] == "envoye"
    await appel(client, "PATCH", f"/admin/contrats/{ct['reference']}", {"sms_actifs": False})
    assert (await appel(client, "GET", chemin, entetes=TERRAIN))["etat"] == "coupe"


async def test_etiquettes_du_linge(client: AsyncClient) -> None:
    ct = await contrat(client, structure="Centre de santé communautaire " + "très long " * 10)
    pdf = await appel(client, "GET", f"/admin/contrats/{ct['reference']}/etiquettes.pdf")
    assert pdf.content.startswith(b"%PDF")
