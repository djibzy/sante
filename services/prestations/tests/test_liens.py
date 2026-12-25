"""Les pages ouvertes par lien : la structure suit son linge et ses factures, le partenaire voit
le linge confié et dit quand il est prêt."""

from datetime import date
from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient

from .aides import LUNDI, action, appel, contrat, enlever, journal, partenaire, tour_complet
from .conftest import Horloge


async def cle_de(client: AsyncClient, chemin: str) -> str:
    lien: dict[str, Any] = await appel(client, "POST", chemin)
    assert lien["sms_envoye"] is False  # aucun compte SMS réglé
    assert "https%3A" in lien["whatsapp"] or "cle%3D" in lien["whatsapp"]
    return str(lien["lien"]).split("cle=")[1]


async def test_la_structure_suit_son_linge_et_ses_factures(
    client: AsyncClient, horloge: Horloge
) -> None:
    pressing = await partenaire(client)
    ct = await contrat(client, partenaire_id=pressing["id"])
    autre = await contrat(client, structure="Autre clinique", partenaire_id=pressing["id"])
    rendu = await tour_complet(client, ct["id"], LUNDI, manque=2, drap=10)
    await tour_complet(client, autre["id"], LUNDI, drap=4)
    ligne = (await appel(client, "GET", f"/collectes/{rendu}"))["lignes"][0]["id"]
    regle = {"ligne_id": ligne, "issue": "remboursee", "quantite": 1, "montant": 5_000}
    await appel(client, "POST", f"/collectes/{rendu}/reglements", regle, attendu=201)
    horloge.au(2026, 11, 19)
    dehors = await enlever(client, ct["id"], jour=date(2026, 11, 19), blouse=6)
    await action(client, dehors["reference"], "depot")
    base = f"/contrat/{ct['reference']}"
    cle = await cle_de(client, f"/admin{base.replace('contrat', 'contrats')}/lien-de-suivi")

    suivi = await appel(client, "GET", f"{base}/suivi", entetes=None, cle=cle)
    assert [c["reference"] for c in suivi["collectes"]] == [dehors["reference"], rendu]
    assert suivi["collectes"][0]["libelle_statut"] == "Au lavage"
    assert suivi["collectes"][1]["lignes"][0]["reglements"] == ["1 remboursée"]
    assert suivi["pieces_dehors"] == 6 and suivi["prochain_passage"] == "2026-11-23"
    brut = str(suivi)
    assert "Pressing" not in brut and "5000" not in brut  # ni partenaire, ni montants internes

    horloge.au(2026, 12, 1)
    emises = [
        await appel(
            client, "POST", f"/admin/contrats/{c['reference']}/factures/2026-11", attendu=201
        )
        for c in (ct, autre)
    ]
    suivi = await appel(client, "GET", f"{base}/suivi", entetes=None, cle=cle)
    assert [f["reference"] for f in suivi["factures"]] == [emises[0]["reference"]]
    pdf = f"{base}/factures/{{}}.pdf"
    await appel(client, "GET", pdf.format(emises[0]["reference"]), entetes=None, cle=cle)
    await appel(  # la facture d'une autre structure reste fermée
        client, "GET", pdf.format(emises[1]["reference"]), entetes=None, attendu=404, cle=cle
    )
    await appel(client, "GET", f"{base}/suivi", entetes=None, attendu=404, cle="fausse")


async def test_l_ecran_du_partenaire(app: FastAPI, client: AsyncClient, horloge: Horloge) -> None:
    pressing = await partenaire(client)
    rival = await partenaire(client, nom="Autre pressing")
    ct = await contrat(client, partenaire_id=pressing["id"])
    loin = await contrat(client, structure="Ailleurs", partenaire_id=rival["id"])
    await tour_complet(client, ct["id"], date(2026, 11, 12), blouse=10)
    bon = (await enlever(client, ct["id"], drap=5))["reference"]
    chez_le_rival = (await enlever(client, loin["id"], drap=5))["reference"]
    await action(client, bon, "depot")
    await action(client, chez_le_rival, "depot")
    base = f"/partenaire/{pressing['id']}"
    cle = await cle_de(client, f"/admin/partenaires/{pressing['id']}/lien")

    espace = await appel(client, "GET", base, entetes=None, cle=cle)
    assert [(c["reference"], c["marque"], c["prete"]) for c in espace["collectes"]] == [
        (bon, ct["reference"], False)
    ]
    assert (espace["mois"][0]["pieces"], espace["mois"][0]["montant"]) == (10, 3_000)
    assert "Pasteur" not in str(espace)  # la marque suffit, jamais le nom de la structure
    espace = await appel(client, "POST", f"{base}/collectes/{bon}/prete", entetes=None, cle=cle)
    assert espace["collectes"][0]["prete"] is True
    await appel(client, "POST", f"{base}/collectes/{bon}/prete", entetes=None, cle=cle)
    assert (await journal(app)).count("collecte.prete") == 1
    ailleurs = f"{base}/collectes/{chez_le_rival}/prete"
    await appel(client, "POST", ailleurs, entetes=None, attendu=404, cle=cle)
    await appel(client, "GET", f"/partenaire/{rival['id']}", entetes=None, attendu=404, cle=cle)
    # Un partenaire qui ne travaille plus avec nous perd son lien.
    await appel(client, "PATCH", f"/admin/partenaires/{pressing['id']}", {"est_actif": False})
    await appel(client, "GET", base, entetes=None, attendu=404, cle=cle)
