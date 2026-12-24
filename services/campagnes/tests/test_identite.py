"""L'identité d'une campagne (logo, couleur, slogan, signataire) et ses attestations : un numéro
gardé d'un téléchargement à l'autre, vérifiable en ligne, et toutes les attestations en un PDF."""

from io import BytesIO
from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image
from pypdf import PdfReader
from sqlalchemy import select

from campagnes.models import AttestationEmise

from .aides import (
    API,
    PROPRIETAIRE,
    activite,
    benevole,
    campagne,
    journal,
    lancer,
    mission,
    nommer_editeur,
    ok,
)

ADRESSE = "https://campagnes.exemple.ml"


def _texte(contenu: bytes) -> str:
    pages = PdfReader(BytesIO(contenu)).pages
    return " ".join(" ".join(page.extract_text().split()) for page in pages)


def _png() -> bytes:
    sortie = BytesIO()
    Image.new("RGB", (120, 120), (176, 30, 45)).save(sortie, "PNG")
    return sortie.getvalue()


async def _deposer(client: AsyncClient, ref: str, nom: str, octets: bytes) -> dict[str, Any]:
    reponse = await client.post(
        f"{API}/campagnes/{ref}/fichiers",
        headers=PROPRIETAIRE,
        files={"fichier": (nom, octets, "application/octet-stream")},
        data={"atteste": "true", "categorie": "identite"},
    )
    resultat: dict[str, Any] = await ok(reponse, 201)
    return resultat


async def _identite(
    client: AsyncClient, ref: str, revision: int, attendu: int = 200, **champs: Any
) -> Any:
    corps = {
        "slogan": "Informé, protégé : parlons-en",
        "couleur": "#b01e2d",
        "logo_id": None,
        "signataire_nom": "Djibril Coulibaly",
        "signataire_fonction": "Coordinateur de la campagne",
        "revision_attendue": revision,
        **champs,
    }
    return await ok(
        await client.put(f"{API}/campagnes/{ref}/identite", headers=PROPRIETAIRE, json=corps),
        attendu,
    )


async def test_l_identite_de_la_campagne(app: FastAPI, client: AsyncClient) -> None:
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    assert ca["identite"] == {
        "slogan": "", "couleur": "", "logo": False, "mot_diese": "#ParlonsVIH",
    }  # fmt: skip
    await nommer_editeur(client)
    awa, _ = await benevole(client, 20, [ref])

    # Une couleur trop claire pour un texte blanc, un logo qui n'est pas une image : refusés.
    trop_claire = await _identite(client, ref, ca["revision"], 422, couleur="#ffd84d")
    assert "trop claire" in str(trop_claire["detail"])
    pdf = await _deposer(client, ref, "charte.pdf", b"%PDF-1.4\n%%EOF\n")
    pas_image = await _identite(client, ref, ca["revision"], 422, logo_id=pdf["id"])
    assert "image" in pas_image["detail"]

    image = await _deposer(client, ref, "logo.png", _png())
    reglee = await _identite(client, ref, ca["revision"], logo_id=image["id"], couleur="#B01E2D")
    assert reglee["identite"] == {
        "slogan": "Informé, protégé : parlons-en", "couleur": "#b01e2d", "logo": True,
        "mot_diese": "#ParlonsVIH",
    }  # fmt: skip
    assert reglee["signataire_fonction"] == "Coordinateur de la campagne"
    # Une ancienne version du formulaire n'écrase pas la nouvelle.
    await _identite(client, ref, ca["revision"], 409)
    assert "campagne.identite" in await journal(app)

    # Le bénévole voit l'identité et lit le logo ; ailleurs, la campagne reste inconnue.
    missions = await ok(await client.get(f"{API}/espace-benevole", headers=awa))
    assert missions["campagnes"][0]["identite"]["logo"] is True
    logo = await client.get(f"{API}/campagnes/{ref}/logo", headers=awa)
    assert logo.status_code == 200 and logo.headers["content-type"] == "image/png"
    autre = await campagne(client, nom="Autre campagne")
    assert (
        await client.get(f"{API}/campagnes/{autre['reference']}/logo", headers=awa)
    ).status_code == 404

    # L'exemple montre la présentation, sans valeur.
    exemple = await client.get(f"{API}/campagnes/{ref}/attestation-exemple", headers=PROPRIETAIRE)
    texte = _texte(exemple.content)
    assert "EXEMPLE" in texte and "Prénom Nom" in texte
    assert "Coordinateur de la campagne" in texte and "Djibril Coulibaly" in texte
    assert "« Informé, protégé : parlons-en »" in texte
    assert (
        await client.get(f"{API}/campagnes/{ref}/attestation-exemple", headers=awa)
    ).status_code == 403


async def test_une_attestation_garde_son_numero_et_se_verifie(
    app: FastAPI, client: AsyncClient
) -> None:
    app.state.parametres.adresse_site = ADRESSE
    ca = await lancer(client, await campagne(client, commune="Bamako"))
    ref = ca["reference"]
    await _identite(client, ref, ca["revision"])
    await nommer_editeur(client)
    awa, fiche = await benevole(client, 20, [ref])
    _, fiche_binta = await benevole(client, 21, [ref], prenom="Binta", telephone="76 00 00 02")
    causerie = await activite(client, ref, titre="Causerie au marché")
    await mission(client, ref, fiche, causerie, statut="realisee", presence="present", heures=2)
    await mission(client, ref, fiche_binta, causerie)  # proposée, pas tenue

    chemin = f"{API}/espace-benevole/attestation/{ref}"
    premiere = _texte((await client.get(chemin, headers=awa)).content)
    seconde = _texte((await client.get(chemin, headers=awa)).content)
    async with app.state.sessions() as session:
        (emise,) = list(await session.scalars(select(AttestationEmise)))
    assert emise.emissions == 2 and emise.titulaire == "Awa Diallo"
    assert emise.numero in premiere and emise.numero in seconde
    assert "Attestation vérifiable" in premiere and f"{ADRESSE}/verifier" in premiere
    assert "Coordinateur de la campagne" in premiere

    # Vérification ouverte à tous : le prénom et l'initiale, la campagne, la date.
    verifiee = await ok(await client.get(f"{API}/attestations/{emise.numero.lower()}"))
    assert verifiee["titulaire"] == "Awa D." and verifiee["campagne"] == "Parlons VIH"
    assert verifiee["reference"] == ref and verifiee["nom_efface"] is False
    assert "telephone" not in verifiee
    for faux in ("AT-101-00000000", "n'importe quoi"):
        assert (await client.get(f"{API}/attestations/{faux}")).status_code == 404

    # En lot : une page par bénévole qui a tenu une mission, avec le même numéro.
    lot = await client.get(f"{API}/campagnes/{ref}/attestations", headers=PROPRIETAIRE)
    assert lot.status_code == 200
    pages = PdfReader(BytesIO(lot.content)).pages
    assert len(pages) == 1 and emise.numero in _texte(lot.content)
    assert "Binta" not in _texte(lot.content)
    assert (await client.get(f"{API}/campagnes/{ref}/attestations", headers=awa)).status_code == 403
    assert "attestation.lot" in await journal(app)

    # La personne efface son compte : le numéro reste vérifiable, sans son nom.
    await ok(await client.post(f"{API}/moi/oubli", headers=awa), 204)
    effacee = await ok(await client.get(f"{API}/attestations/{emise.numero}"))
    assert effacee["titulaire"] == "" and effacee["nom_efface"] is True
