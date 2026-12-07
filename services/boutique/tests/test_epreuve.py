"""Papeterie : l'épreuve, validée par le client (ou notée par l'équipe) avant l'impression."""

from io import BytesIO

from fastapi import FastAPI
from httpx import AsyncClient
from pypdf import PdfReader
from sqlalchemy import select

from boutique.models import JournalAudit

from .aides import commander, fiche, ligne
from .conftest import jeton
from .test_equipe import FauxAnnuaire, ajouter, annuaire, jeton_de  # noqa: F401 (fixture)
from .test_papeterie import ADMIN, CABINET, ordonnanciers


def texte(contenu: bytes) -> str:
    return " ".join(page.extract_text() for page in PdfReader(BytesIO(contenu)).pages)


async def test_epreuve_du_client(app: FastAPI, client: AsyncClient) -> None:
    registre = await fiche(client, "registre-de-caisse")
    creee = await commander(
        client,
        [
            await ordonnanciers(client, 2, numero_debut=1201),
            {"produit_id": registre["id"], "quantite": 1, "en_tete": CABINET},
            await ligne(client, "kit-hygiene"),
        ],
    )
    reference, cle = creee["commande"]["reference"], creee["cle_suivi"]
    epreuve = creee["commande"]["epreuve"]
    assert epreuve == {"validee": False, "validee_le": None, "par": None, "peut_valider": True}

    pdf = await client.get(f"/api/v1/suivi/{reference}/epreuve.pdf", params={"cle": cle})
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    lu = texte(pdf.content)
    assert len(PdfReader(BytesIO(pdf.content)).pages) == 2  # un article imprimé par page
    for attendu in ("ÉPREUVE", "Cabinet médical Kabala", "Dr Awa Coulibaly", "ML-1234"):
        assert attendu in lu
    assert "N° 0001201" in lu and "du 1 201 au 1 300" in lu
    assert "Kit" not in lu  # vendu tel quel : rien à imprimer
    mauvaise_cle = await client.get(
        f"/api/v1/suivi/{reference}/epreuve.pdf", params={"cle": "x" * 30}
    )
    assert mauvaise_cle.status_code == 404

    valider = f"/api/v1/suivi/{reference}/epreuve/validation"
    validee = await client.post(valider, params={"cle": cle})
    assert validee.status_code == 200, validee.text
    vue = validee.json()["epreuve"]
    assert (vue["validee"], vue["par"], vue["peut_valider"]) == (True, "client", False)
    assert (await client.post(valider, params={"cle": cle})).status_code == 409  # déjà fait
    bon = await client.get(f"/api/v1/suivi/{reference}/epreuve.pdf", params={"cle": cle})
    assert "BON À TIRER" in texte(bon.content) and "validé par le client" in texte(bon.content)

    async with app.state.sessions() as session:
        journal = await session.scalar(
            select(JournalAudit).where(JournalAudit.action == "epreuve.validee")
        )
        assert journal is not None and journal.details == {"par": "client"}


async def test_rien_a_imprimer(client: AsyncClient) -> None:
    creee = await commander(client, [await ligne(client, "kit-hygiene")])
    reference, cle = creee["commande"]["reference"], creee["cle_suivi"]
    assert creee["commande"]["epreuve"] is None
    pdf = await client.get(f"/api/v1/suivi/{reference}/epreuve.pdf", params={"cle": cle})
    assert pdf.status_code == 404
    valider = await client.post(
        f"/api/v1/suivi/{reference}/epreuve/validation", params={"cle": cle}
    )
    assert valider.status_code == 404
    # Rien à imprimer : la confirmation ne demande pas d'épreuve.
    confirmee = await client.post(
        f"/api/v1/admin/commandes/{reference}/statut", json={"statut": "confirmee"}, headers=ADMIN
    )
    assert confirmee.status_code == 200


async def test_correction_puis_nouvelle_epreuve(client: AsyncClient) -> None:
    registre = await fiche(client, "registre-de-caisse")
    premiere = {"produit_id": registre["id"], "quantite": 1, "en_tete": CABINET}
    creee = await commander(client, [premiere])
    reference = creee["commande"]["reference"]
    base = f"/api/v1/admin/commandes/{reference}"
    refus = await client.post(f"{base}/epreuve/validation", json={"note": "ok"}, headers=jeton())
    assert refus.status_code == 403
    note = {"note": "Validée sur WhatsApp"}
    validee = await client.post(f"{base}/epreuve/validation", json=note, headers=ADMIN)
    assert validee.status_code == 200, validee.text
    assert (
        validee.json()["historique_complet"][-1]["note"] == "Épreuve validée (Validée sur WhatsApp)"
    )

    # Le client demande une autre adresse : l'équipe corrige, l'épreuve est à revalider.
    corrigee = {**premiere, "en_tete": {**CABINET, "adresse": "Hamdallaye ACI 2000"}}
    reponse = await client.put(
        f"{base}/articles", json={"lignes": [corrigee], "prevenir_client": False}, headers=ADMIN
    )
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["epreuve"]["validee"] is False
    pdf = await client.get(f"{base}/epreuve.pdf", headers=ADMIN)
    assert "Hamdallaye ACI 2000" in texte(pdf.content) and "ÉPREUVE" in texte(pdf.content)
    refus = await client.post(f"{base}/statut", json={"statut": "confirmee"}, headers=ADMIN)
    assert refus.status_code == 409


async def test_le_devis_s_accepte_apres_l_epreuve(client: AsyncClient) -> None:
    registre = await fiche(client, "registre-de-caisse")
    demande = await client.post(
        "/api/v1/devis",
        json={
            "etablissement": "Cabinet médical Kabala",
            "client": {"nom": "Dr Awa Coulibaly", "telephone": "66 44 22 11"},
            "lignes": [{"produit_id": registre["id"], "quantite": 10, "en_tete": CABINET}],
        },
    )
    reference, cle = demande.json()["commande"]["reference"], demande.json()["cle_suivi"]
    envoye = await client.put(
        f"/api/v1/admin/commandes/{reference}/devis",
        json={"lignes": [{"produit_id": registre["id"], "quantite": 10}]},
        headers=ADMIN,
    )
    assert envoye.status_code == 200, envoye.text
    accepter = f"/api/v1/suivi/{reference}/acceptation"
    refus = await client.post(accepter, params={"cle": cle})
    assert refus.status_code == 409
    assert refus.json()["detail"].startswith("L'épreuve n'est pas encore validée")
    await client.post(f"/api/v1/suivi/{reference}/epreuve/validation", params={"cle": cle})
    accepte = await client.post(accepter, params={"cle": cle})
    assert accepte.status_code == 200, accepte.text
    assert accepte.json()["statut"] == "confirmee"
    # Fabrication lancée : l'épreuve est figée.
    assert accepte.json()["epreuve"]["peut_valider"] is False


async def test_l_imprimeur_recoit_le_bon_a_tirer(
    client: AsyncClient,
    annuaire: FauxAnnuaire,  # noqa: F811
) -> None:
    sidibe = annuaire.creer("+22376998877", "Imprimerie Sidibé")
    imprimeur = (await ajouter(client, "76 99 88 77", "partenaire", metier="impression")).json()
    registre = await fiche(client, "registre-de-caisse")
    creee = await commander(
        client, [{"produit_id": registre["id"], "quantite": 1, "en_tete": CABINET}]
    )
    reference = creee["commande"]["reference"]
    await client.put(
        f"/api/v1/admin/commandes/{reference}/confiee",
        json={"membre_id": imprimeur["id"]},
        headers=ADMIN,
    )
    entetes = jeton_de(sidibe.compte_id, ["boutique:partenaire"], "Imprimerie Sidibé")
    vue = (await client.get("/api/v1/partenaire/commandes", headers=entetes)).json()[0]
    assert vue["bon_a_tirer"] is False
    pdf = f"/api/v1/partenaire/commandes/{reference}/epreuve.pdf"
    assert (await client.get(pdf, headers=entetes)).status_code == 409

    await client.post(
        f"/api/v1/suivi/{reference}/epreuve/validation", params={"cle": creee["cle_suivi"]}
    )
    vue = (await client.get("/api/v1/partenaire/commandes", headers=entetes)).json()[0]
    assert vue["bon_a_tirer"] is True
    bon = await client.get(pdf, headers=entetes)
    assert bon.status_code == 200 and "BON À TIRER" in texte(bon.content)
