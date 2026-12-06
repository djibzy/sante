"""Impression et broderie à la demande : le client envoie son logo depuis la fiche, le logo
suit la commande jusqu'à l'atelier et à l'étiquette, sans jamais avoir d'adresse publique."""

import os
import time
from io import BytesIO
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient, Response
from PIL import Image
from pypdf import PdfReader
from sqlalchemy import select, text

from boutique import logos
from boutique.entretien import entretenir
from boutique.models import Commande, JournalAudit, LigneCommande, OrdreFabrication

from .aides import commander, ligne
from .conftest import jeton

ADMIN = jeton(["boutique:admin"])
ATELIER = jeton(["boutique:atelier"], nom="Atelier Bibou")


def image_png() -> bytes:
    """Logo sur fond transparent, comme ceux que les structures envoient."""
    image = Image.new("RGBA", (900, 600), (0, 0, 0, 0))
    image.paste((16, 0, 208, 255), (200, 150, 700, 450))
    tampon = BytesIO()
    image.save(tampon, "PNG")
    return tampon.getvalue()


async def envoyer(client: AsyncClient, contenu: bytes, nom: str = "logo.png") -> Response:
    return await client.post("/api/v1/logos", files={"fichier": (nom, contenu, "image/png")})


async def jeton_logo(client: AsyncClient) -> str:
    reponse = await envoyer(client, image_png())
    assert reponse.status_code == 201, reponse.text
    nom: str = reponse.json()["logo"]
    return nom


async def blouse_avec_logo(
    client: AsyncClient, logo: str, emplacement: str | None = "dos"
) -> dict[str, Any]:
    demandee = await ligne(client, "blouse-medicale-brodee", "M")
    return {**demandee, "logo": logo, "emplacement_logo": emplacement}


async def test_le_logo_suit_la_commande_jusqu_a_l_atelier(
    app: FastAPI, client: AsyncClient
) -> None:
    dossier = Path(app.state.parametres.dossier_medias)
    logo = await jeton_logo(client)
    assert (dossier / "logos" / logo).is_file()
    assert not (dossier / "photos" / logo).exists()  # jamais dans le dossier public
    assert (await client.get(f"/medias/logos/{logo}")).status_code == 404
    assert (await client.get(f"/medias/photos/{logo}")).status_code == 404

    chiffrage = await client.post(
        "/api/v1/panier/chiffrage", json={"lignes": [await blouse_avec_logo(client, logo)]}
    )
    chiffree = chiffrage.json()["lignes"][0]
    assert (chiffree["logo"], chiffree["emplacement_logo"], chiffree["a_la_demande"]) == (
        logo,
        "dos",
        True,
    )

    creee = await commander(client, [await blouse_avec_logo(client, logo)])
    reference = creee["commande"]["reference"]
    vue = creee["commande"]["lignes"][0]
    assert (vue["logo"], vue["emplacement_logo"]) == (logo, "dos")

    # La gestion voit le logo ; personne d'autre.
    adresse = f"/api/v1/admin/commandes/{reference}/lignes/{vue['id']}/logo"
    assert (await client.get(adresse)).status_code == 401
    assert (await client.get(adresse, headers=jeton())).status_code == 403
    lu = await client.get(adresse, headers=ADMIN)
    assert lu.status_code == 200 and lu.headers["content-type"] == "image/webp"
    assert lu.headers["cache-control"].startswith("private")
    with Image.open(BytesIO(lu.content)) as image:
        assert image.size == (900, 600)

    # Confirmée : l'atelier reçoit l'ordre avec l'emplacement, l'image et l'étiquette.
    reponse = await client.post(
        f"/api/v1/admin/commandes/{reference}/statut", json={"statut": "confirmee"}, headers=ADMIN
    )
    assert reponse.status_code == 200, reponse.text
    ordres = (await client.get("/api/v1/atelier/ordres", headers=ATELIER)).json()
    assert [(o["poste"], o["logo"]) for o in ordres] == [("broderie", "dos")]
    image_atelier = await client.get(
        f"/api/v1/atelier/ordres/{ordres[0]['id']}/logo", headers=ATELIER
    )
    assert image_atelier.status_code == 200
    assert image_atelier.content == lu.content
    sans_droit = await client.get(f"/api/v1/atelier/ordres/{ordres[0]['id']}/logo", headers=jeton())
    assert sans_droit.status_code == 403

    pdf = await client.get("/api/v1/atelier/etiquettes.pdf", headers=ATELIER)
    texte = PdfReader(BytesIO(pdf.content)).pages[0].extract_text()
    assert "Logo du client : dos" in texte


async def test_logo_refuse_ou_introuvable(app: FastAPI, client: AsyncClient) -> None:
    pdf = await client.post(
        "/api/v1/logos", files={"fichier": ("logo.pdf", b"%PDF-1.4 ...", "application/pdf")}
    )
    assert pdf.status_code == 422
    assert "image lisible" in pdf.json()["detail"]

    app.state.parametres.taille_max_photo = 1000
    assert (await envoyer(client, image_png())).status_code == 413
    app.state.parametres.taille_max_photo = 8 * 1024 * 1024

    # Un jeton inventé, ou qui ne ressemble pas à un nom de logo, est refusé.
    invente = "0190f7d2-0000-7000-8000-000000000000.webp"
    reponse = await client.post(
        "/api/v1/commandes",
        json={
            "client": {"nom": "Aminata Traoré", "telephone": "76 12 34 56"},
            "livraison": {"mode": "retrait"},
            "lignes": [await blouse_avec_logo(client, invente)],
        },
    )
    assert reponse.status_code == 422
    assert "envoyez-le de nouveau" in reponse.json()["detail"]
    chemin = await blouse_avec_logo(client, "../photos/x.webp")
    reponse = await client.post("/api/v1/panier/chiffrage", json={"lignes": [chemin]})
    assert reponse.status_code == 422

    # Sur un article qui ne se personnalise pas, le logo est ignoré.
    logo = await jeton_logo(client)
    kit = {**(await ligne(client, "kit-hygiene")), "logo": logo, "emplacement_logo": "dos"}
    chiffree = (await client.post("/api/v1/panier/chiffrage", json={"lignes": [kit]})).json()
    assert (chiffree["lignes"][0]["logo"], chiffree["lignes"][0]["a_la_demande"]) == (None, False)


async def test_un_logo_demande_l_acompte(app: FastAPI, client: AsyncClient) -> None:
    app.state.parametres.acompte_pourcent = 50
    app.state.parametres.acompte_postes = ["impression"]  # la broderie seule n'en demande pas
    simple = await ligne(client, "blouse-medicale-brodee", "M")
    sans = await client.post("/api/v1/panier/chiffrage", json={"lignes": [simple]})
    assert sans.json()["acompte"] == 0
    avec = await client.post(
        "/api/v1/panier/chiffrage",
        json={"lignes": [await blouse_avec_logo(client, await jeton_logo(client), None)]},
    )
    assert avec.json()["acompte"] > 0
    assert avec.json()["lignes"][0]["emplacement_logo"] == "poitrine"  # emplacement par défaut


async def test_la_gestion_garde_le_logo_en_corrigeant(app: FastAPI, client: AsyncClient) -> None:
    logo = await jeton_logo(client)
    creee = await commander(client, [await blouse_avec_logo(client, logo)])
    reference = creee["commande"]["reference"]
    vue = creee["commande"]["lignes"][0]
    corrigee = {
        "produit_id": vue["produit_id"],
        "variante_id": vue["variante_id"],
        "quantite": 3,
        "logo": vue["logo"],
        "emplacement_logo": "manche",
    }
    reponse = await client.put(
        f"/api/v1/admin/commandes/{reference}/articles",
        json={"lignes": [corrigee], "prevenir_client": False},
        headers=ADMIN,
    )
    assert reponse.status_code == 200, reponse.text
    ligne_vue = reponse.json()["lignes"][0]
    assert (ligne_vue["quantite"], ligne_vue["logo"], ligne_vue["emplacement_logo"]) == (
        3,
        logo,
        "manche",
    )

    # Le logo d'une autre commande ne s'attache pas à celle-ci.
    autre = await jeton_logo(client)
    reponse = await client.put(
        f"/api/v1/admin/commandes/{reference}/articles",
        json={"lignes": [{**corrigee, "logo": autre}], "prevenir_client": False},
        headers=ADMIN,
    )
    assert reponse.status_code == 422
    assert "n'appartient pas" in reponse.json()["detail"]


async def test_conservation_des_logos(app: FastAPI, client: AsyncClient) -> None:
    dossier = Path(app.state.parametres.dossier_medias)
    garde = await jeton_logo(client)
    orphelin = await jeton_logo(client)
    recent = await jeton_logo(client)
    creee = await commander(client, [await blouse_avec_logo(client, garde)])
    reference = creee["commande"]["reference"]
    await client.post(
        f"/api/v1/admin/commandes/{reference}/statut", json={"statut": "confirmee"}, headers=ADMIN
    )
    vieux = time.time() - logos.ORPHELIN_APRES - 60
    for nom in (garde, orphelin):
        os.utime(dossier / "logos" / nom, (vieux, vieux))

    # Le logo qu'aucune commande ne reprend part au bout d'une semaine ; les autres restent.
    bilan = await entretenir(app.state.sessions, dossier_medias=dossier)
    assert bilan.logos == 1
    assert sorted(p.name for p in (dossier / "logos").iterdir()) == sorted([garde, recent])

    # Commande anonymisée : le logo disparaît, de la base et du disque.
    await client.post(
        f"/api/v1/admin/commandes/{reference}/statut", json={"statut": "annulee"}, headers=ADMIN
    )
    async with app.state.sessions() as session:
        await session.execute(text("UPDATE commandes SET modifie_le = now() - interval '4 years'"))
        await session.commit()
    bilan = await entretenir(app.state.sessions, dossier_medias=dossier)
    assert bilan.commandes == 1
    assert not (dossier / "logos" / garde).exists()
    async with app.state.sessions() as session:
        restes = [
            *await session.scalars(select(LigneCommande.logo)),
            *await session.scalars(select(OrdreFabrication.logo)),
        ]
        assert restes and all(nom is None for nom in restes)
        assert await session.scalar(select(Commande.nom_client)) == "Client anonymisé"


async def test_la_gestion_regle_le_prix_du_logo(app: FastAPI, client: AsyncClient) -> None:
    # Sans prix réglé : rien n'est ajouté, le prix est confirmé au téléphone.
    assert (await client.get("/api/v1/logos/prix")).json() == {
        "poitrine": None,
        "dos": None,
        "manche": None,
    }
    logo = await jeton_logo(client)
    sans = (
        await client.post(
            "/api/v1/panier/chiffrage", json={"lignes": [await blouse_avec_logo(client, logo)]}
        )
    ).json()["lignes"][0]
    assert sans["prix_logo"] is None
    base = sans["prix_unitaire"]

    reglage = {"poitrine": 1_500, "dos": 3_000, "manche": None}
    assert (
        await client.put("/api/v1/admin/logos/prix", json=reglage, headers=jeton())
    ).status_code == 403
    regle = await client.put("/api/v1/admin/logos/prix", json=reglage, headers=ADMIN)
    assert regle.status_code == 200 and regle.json() == reglage
    assert (await client.get("/api/v1/logos/prix")).json() == reglage
    negatif = await client.put("/api/v1/admin/logos/prix", json={"dos": -1}, headers=ADMIN)
    assert negatif.status_code == 422

    dos = {**(await blouse_avec_logo(client, logo)), "quantite": 4}
    chiffrage = (await client.post("/api/v1/panier/chiffrage", json={"lignes": [dos]})).json()
    ligne_dos = chiffrage["lignes"][0]
    assert (ligne_dos["prix_logo"], ligne_dos["prix_unitaire"]) == (3_000, base + 3_000)
    assert ligne_dos["montant"] == 4 * (base + 3_000)
    manche = await blouse_avec_logo(client, logo, "manche")
    ligne_manche = (
        await client.post("/api/v1/panier/chiffrage", json={"lignes": [manche]})
    ).json()["lignes"][0]
    assert (ligne_manche["prix_logo"], ligne_manche["prix_unitaire"]) == (None, base)

    # La commande garde le prix du moment ; la gestion corrige en reprenant le prix réglé.
    creee = await commander(client, [dos])
    assert creee["commande"]["lignes"][0]["prix_unitaire"] == base + 3_000
    async with app.state.sessions() as session:
        actions = list(await session.scalars(select(JournalAudit.action)))
    assert "logos.prix" in actions
