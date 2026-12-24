"""Ce que doit un forfait (suspension, mois entamé), factures numérotées, paiements, envoi du mois,
coût des tournées."""

import io
from datetime import date
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pypdf import PdfReader

from .aides import GESTION, TERRAIN, appel, contrat, journal, partenaire, sms, tour_complet
from .conftest import Horloge


async def forfait(client: AsyncClient, **autres: Any) -> dict[str, Any]:
    donnees = {"formule": "forfait", "forfait_mensuel": 90_000, "debut_le": "2026-11-01"}
    return await contrat(client, **{**donnees, **autres})


async def du(client: AsyncClient, reference: str, mois: str) -> tuple[int, int]:
    releve = await appel(client, "GET", f"/admin/contrats/{reference}/releves/{mois}")
    return releve["jours_dus"], releve["total"]


async def statut(client: AsyncClient, reference: str, valeur: str) -> None:
    await appel(client, "PATCH", f"/admin/contrats/{reference}", {"statut": valeur})


async def test_un_forfait_suspendu_n_est_plus_facture(
    client: AsyncClient, horloge: Horloge
) -> None:
    ct = (await forfait(client))["reference"]
    assert await du(client, ct, "2026-11") == (30, 90_000)
    horloge.au(2026, 11, 11)
    await statut(client, ct, "suspendu")
    assert await du(client, ct, "2026-11") == (10, 30_000)  # du 1er au 10
    assert await du(client, ct, "2026-12") == (0, 0)
    horloge.au(2026, 12, 17)
    await statut(client, ct, "actif")
    assert await du(client, ct, "2026-11") == (10, 30_000)
    assert (await du(client, ct, "2026-12"))[0] == 15  # reprise du 17 au 31
    # Une deuxième suspension s'ajoute à la première.
    horloge.au(2026, 12, 27)
    await statut(client, ct, "suspendu")
    await statut(client, ct, "suspendu")
    assert (await du(client, ct, "2026-12"))[0] == 10
    # Terminé pendant sa suspension : rien de plus n'est dû.
    horloge.au(2026, 12, 30)
    await statut(client, ct, "termine")
    assert (await du(client, ct, "2026-12"))[0] == 10


async def test_mois_entame_au_prorata_ou_entier(client: AsyncClient, horloge: Horloge) -> None:
    au_prorata = await forfait(client, debut_le="2026-11-16")
    entier = await forfait(client, debut_le="2026-11-16", forfait_au_prorata=False)
    assert await du(client, au_prorata["reference"], "2026-11") == (15, 45_000)
    assert await du(client, entier["reference"], "2026-11") == (30, 90_000)
    assert await du(client, entier["reference"], "2026-10") == (0, 0)
    # Même sans prorata, une suspension n'est pas due.
    horloge.au(2026, 11, 21)
    await statut(client, entier["reference"], "suspendu")
    assert await du(client, entier["reference"], "2026-11") == (20, 60_000)
    fini = await forfait(client, fin_le="2026-11-10")
    assert await du(client, fini["reference"], "2026-11") == (10, 30_000)


async def test_facture_numerotee_figee_et_paiements(
    app: FastAPI, client: AsyncClient, horloge: Horloge
) -> None:
    await appel(
        client,
        "PUT",
        "/admin/reglages",
        {"coordonnees": "Hamdallaye", "mentions_legales": "RCCM TEST", "delai_paiement_jours": 15},
    )
    ct = (await forfait(client, notes="Client difficile"))["reference"]
    emettre = f"/admin/contrats/{ct}/factures/2026-11"
    refus = await appel(client, "POST", emettre, attendu=409)
    assert "pas fini" in refus["detail"]
    horloge.au(2026, 12, 2)
    facture = await appel(client, "POST", emettre, attendu=201)
    assert (facture["reference"], facture["montant"]) == ("P2026-00001", 90_000)
    assert (facture["echeance_le"], facture["etat"]) == ("2026-12-17", "a_payer")
    assert (await appel(client, "POST", emettre, attendu=201))["reference"] == "P2026-00001"

    # Le contrat et les réglages changent : la facture, non.
    await appel(client, "PATCH", f"/admin/contrats/{ct}", {"forfait_mensuel": 10})
    await appel(client, "PUT", "/admin/reglages", {"mentions_legales": "AUTRE"})
    pdf = await appel(client, "GET", "/admin/factures/P2026-00001.pdf")
    texte = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages)
    for attendu in ("Facture", "P2026-00001", "90 000 FCFA", "RCCM TEST", "17/12/2026"):
        assert attendu in texte, attendu
    assert "AUTRE" not in texte and "difficile" not in texte

    paiements = "/admin/factures/P2026-00001/paiements"
    corps = {"montant": 50_000, "moyen": "orange_money", "recu_le": "2026-12-02"}
    facture = await appel(client, "POST", paiements, corps, attendu=201)
    assert (facture["etat"], facture["reste"]) == ("en_partie", 40_000)
    trop = await appel(client, "POST", paiements, corps, attendu=422)
    assert trop["detail"] == "Il reste 40 000 FCFA à payer sur cette facture"
    await appel(client, "POST", paiements, {**corps, "recu_le": "2027-01-01"}, attendu=422)
    horloge.au(2026, 12, 18)
    assert (await appel(client, "GET", "/admin/factures/P2026-00001"))["etat"] == "en_retard"
    impayees = await appel(client, "GET", "/admin/factures/impayees")
    assert (impayees["reste"], impayees["en_retard"]) == (40_000, 40_000)

    # Payée en partie : elle ne s'annule pas avant ses paiements.
    motif = {"motif": "Erreur de saisie"}
    await appel(client, "POST", "/admin/factures/P2026-00001/annulation", motif, attendu=409)
    paiement = facture["paiements"][0]["id"]
    await appel(client, "POST", f"{paiements}/{paiement}/annulation", motif)
    await appel(client, "POST", f"{paiements}/{paiement}/annulation", motif, attendu=409)
    annulee = await appel(client, "POST", "/admin/factures/P2026-00001/annulation", motif)
    assert (annulee["etat"], annulee["reste"]) == ("annulee", 0)
    # Le numéro annulé reste pris ; la nouvelle facture prend le suivant.
    await appel(client, "PATCH", f"/admin/contrats/{ct}", {"forfait_mensuel": 80_000})
    nouvelle = await appel(client, "POST", emettre, attendu=201)
    assert (nouvelle["reference"], nouvelle["montant"]) == ("P2026-00002", 80_000)
    await appel(client, "GET", "/admin/factures/P2026-00001", attendu=403, entetes=TERRAIN)
    traces = await journal(app)
    for action in ("facture.emise", "facture.paiement", "facture.paiement_annule"):
        assert action in traces
    assert (await appel(client, "GET", "/admin/factures/n-importe-quoi", attendu=404))["detail"]


@pytest.mark.parametrize("branche", [False, True])
async def test_envoi_du_mois_par_lien(
    app: FastAPI, client: AsyncClient, horloge: Horloge, branche: bool
) -> None:
    app.state.parametres.url_publique = "https://prestations.exemple"
    if branche:
        app.state.parametres.sms_fournisseur = "orange"
    await forfait(client)
    sans_prix = await contrat(client, structure="Cabinet Sourire", tarifs={})
    pressing = await partenaire(client)
    await appel(
        client,
        "PATCH",
        f"/admin/contrats/{sans_prix['reference']}",
        {"partenaire_id": pressing["id"]},
    )
    await tour_complet(client, sans_prix["id"], date(2026, 11, 16), blouse=3)
    horloge.au(2026, 12, 1)
    bilan = await appel(client, "POST", "/admin/releves/2026-11/envoi")
    assert [e["facture"]["reference"] for e in bilan["envois"]] == ["P2026-00001"]
    assert len(bilan["refus"]) == 1 and "Des prix manquent" in bilan["refus"][0]
    envoi = bilan["envois"][0]
    assert envoi["sms_envoye"] is branche  # jamais « envoyé » si rien ne part
    assert envoi["whatsapp"].startswith("https://wa.me/22376000001?text=")
    assert any(envoi["lien"] in n.message for n in await sms(app)) is branche

    # Cliquer deux fois ne renvoie rien, et ne casse pas le premier lien.
    encore = await appel(client, "POST", "/admin/releves/2026-11/envoi")
    assert encore["envois"] == [] and encore["deja_envoyees"] == 1
    chemin, cle = envoi["lien"].removeprefix("https://prestations.exemple").split("?cle=")
    recue = await appel(client, "GET", chemin, entetes=None, cle=cle)
    assert (recue["montant"], recue["etat"]) == (90_000, "a_payer")
    pdf = await appel(client, "GET", f"{chemin}.pdf", entetes=None, cle=cle)
    assert pdf.content.startswith(b"%PDF")
    await appel(client, "GET", chemin, entetes=None, attendu=404, cle="mauvaise")
    await appel(client, "GET", chemin, entetes=None, attendu=404)


async def test_essence_et_temps_dans_la_marge(client: AsyncClient, horloge: Horloge) -> None:
    pressing = await partenaire(client)
    ct = await contrat(client, partenaire_id=pressing["id"])
    await tour_complet(client, ct["id"], date(2026, 11, 16), blouse=10)
    horloge.au(2026, 11, 19)
    await tour_complet(client, ct["id"], date(2026, 11, 17), blouse=10)
    ligne = (await appel(client, "GET", "/admin/releves/2026-11"))["contrats"][0]
    assert (ligne["passages"], ligne["cout_tournee"], ligne["marge_nette"]) == (3, None, None)
    await appel(client, "PUT", "/admin/reglages", {"cout_passage": 1_000})
    synthese = await appel(client, "GET", "/admin/releves/2026-11")
    assert synthese["contrats"][0]["marge"] == 4_000
    assert (synthese["cout_tournee"], synthese["marge_nette"]) == (3_000, 1_000)
    # Une structure plus éloignée a son propre coût.
    await appel(client, "PATCH", f"/admin/contrats/{ct['reference']}", {"cout_passage": 2_000})
    assert (await appel(client, "GET", "/admin/releves/2026-11"))["marge_nette"] == -2_000


async def test_un_retour_du_mois_facture(client: AsyncClient, horloge: Horloge) -> None:
    pressing = await partenaire(client)
    ct = await contrat(client, partenaire_id=pressing["id"])
    bon = await tour_complet(client, ct["id"], date(2026, 11, 16), blouse=10)
    horloge.au(2026, 11, 30)
    dehors = await appel(
        client,
        "POST",
        "/collectes",
        {
            "contrat_id": ct["id"],
            "jour": "2026-11-30",
            "lignes": [{"article": "blouse", "quantite": 4}],
            "remis_par": "Awa",
        },
        attendu=201,
    )
    await appel(client, "POST", f"/collectes/{dehors['reference']}/depot", {})
    horloge.au(2026, 12, 1)
    await appel(client, "POST", f"/admin/contrats/{ct['reference']}/factures/2026-11", attendu=201)
    correction = {"lignes": [{"article": "blouse", "quantite": 9}], "motif": "Mal compté"}
    refus = await appel(
        client, "POST", f"/admin/collectes/{bon}/correction", correction, attendu=409
    )
    assert "déjà facturé" in refus["detail"]
    # Retour fait le 30 sans réseau, arrivé après la facture : il compte en décembre.
    rendu = await appel(
        client,
        "POST",
        f"/collectes/{dehors['reference']}/retour",
        {
            "lignes": [{"article": "blouse", "quantite": 4}],
            "recu_par": "Awa",
            "fait_le": "2026-11-30T17:00:00Z",
        },
    )
    assert rendu["rendue_le"].startswith("2026-12-01")


async def test_les_factures_restent_a_la_gestion(client: AsyncClient) -> None:
    for chemin in ("/admin/factures/impayees", "/admin/reglages", "/admin/a-traiter"):
        await appel(client, "GET", chemin, attendu=403, entetes=TERRAIN)
        await appel(client, "GET", chemin, attendu=401, entetes=None)
        await appel(client, "GET", chemin, entetes=GESTION)
