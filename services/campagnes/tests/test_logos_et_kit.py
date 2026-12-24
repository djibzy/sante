"""Les logos de plus de l'attestation (structure porteuse, thème, partenaires après leur accord
écrit) et le kit d'habillage de la campagne, que bénévoles et créateurs de contenus téléchargent."""

import zipfile
from dataclasses import replace
from datetime import date
from io import BytesIO
from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image
from pypdf import PdfReader

from campagnes import documents, kit, mots_dieses

from .aides import API, PROPRIETAIRE, benevole, campagne, journal, lancer, nommer_editeur, ok


def _png(couleur: tuple[int, int, int, int], taille: tuple[int, int] = (160, 80)) -> bytes:
    sortie = BytesIO()
    image = Image.new("RGBA", (taille[0] + 40, taille[1] + 40), (0, 0, 0, 0))
    image.paste(Image.new("RGBA", taille, couleur), (20, 20))
    image.save(sortie, "PNG")
    return sortie.getvalue()


ROUGE = _png((227, 24, 55, 255))
BLANC = _png((255, 255, 255, 255))


async def _deposer(client: AsyncClient, ref: str, nom: str, octets: bytes) -> str:
    reponse = await client.post(
        f"{API}/campagnes/{ref}/fichiers",
        headers=PROPRIETAIRE,
        files={"fichier": (nom, octets, "application/octet-stream")},
        data={"atteste": "true", "categorie": "identite"},
    )
    resultat: dict[str, Any] = await ok(reponse, 201)
    return str(resultat["id"])


async def _logos(
    client: AsyncClient, ref: str, revision: int, logos: list[dict[str, Any]], attendu: int = 200
) -> Any:
    return await ok(
        await client.put(
            f"{API}/campagnes/{ref}/logos-attestation",
            headers=PROPRIETAIRE,
            json={"logos": logos, "revision_attendue": revision},
        ),
        attendu,
    )


def _texte(contenu: bytes) -> str:
    return " ".join(" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(contenu)).pages)


async def test_les_logos_de_l_attestation(app: FastAPI, client: AsyncClient) -> None:
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    vide = await ok(
        await client.get(f"{API}/campagnes/{ref}/logos-attestation", headers=PROPRIETAIRE)
    )
    assert vide["logos"] == [] and vide["maximum"]["partenaire"] == 4

    porteur = await _deposer(client, ref, "yasal.png", ROUGE)
    ruban = await _deposer(client, ref, "ruban.png", ROUGE)
    studio = await _deposer(client, ref, "studio.png", BLANC)
    charte = await _deposer(client, ref, "charte.pdf", b"%PDF-1.4\n%%EOF\n")
    revision = ca["revision"]

    # Un partenaire sans accord écrit, un fichier qui n'est pas une image, deux thèmes : refusés.
    sans_accord = await _logos(client, ref, revision, [
        {"fichier_id": studio, "role": "partenaire", "nom": "Tchete Studio"},
    ], 422)  # fmt: skip
    assert "accord écrit" in sans_accord["detail"]
    pas_image = await _logos(client, ref, revision, [
        {"fichier_id": charte, "role": "porteur", "nom": "Yasal Santé"},
    ], 422)  # fmt: skip
    assert "image" in pas_image["detail"]
    deux_themes = await _logos(client, ref, revision, [
        {"fichier_id": ruban, "role": "theme"}, {"fichier_id": ruban, "role": "theme"},
    ], 422)  # fmt: skip
    assert "au plus" in deux_themes["detail"]

    reglees = await _logos(client, ref, revision, [
        {"fichier_id": porteur, "role": "porteur", "nom": "Yasal Santé"},
        {"fichier_id": ruban, "role": "theme"},
        {"fichier_id": studio, "role": "partenaire", "nom": "Tchete Studio",
         "accord": "Courrier du 28 novembre 2026"},
    ])  # fmt: skip
    assert [logo["role"] for logo in reglees["logos"]] == ["porteur", "theme", "partenaire"]
    assert all(logo["imprime"] for logo in reglees["logos"])
    assert reglees["revision"] == revision + 1
    # Une ancienne version du formulaire n'écrase pas la nouvelle.
    await _logos(client, ref, revision, [], 409)
    assert "campagne.logos" in await journal(app)

    # Le partenaire paraît sur l'attestation, sous « En partenariat avec ».
    exemple = await client.get(f"{API}/campagnes/{ref}/attestation-exemple", headers=PROPRIETAIRE)
    assert exemple.status_code == 200
    assert "En partenariat avec" in _texte(exemple.content)

    # La liste se règle en entier : vide, plus de logos, et l'attestation redevient simple.
    await _logos(client, ref, reglees["revision"], [])
    exemple = await client.get(f"{API}/campagnes/{ref}/attestation-exemple", headers=PROPRIETAIRE)
    assert "En partenariat avec" not in _texte(exemple.content)


def test_un_logo_blanc_est_reconnu_et_ses_marges_retirees() -> None:
    blanc = documents.preparer_logo(BLANC)
    rouge = documents.preparer_logo(ROUGE)
    assert blanc is not None and rouge is not None
    assert blanc[2] is True and rouge[2] is False
    # Les marges transparentes sont retirées : 160 × 80, soit 2 pour 1.
    assert blanc[1] == 2
    assert documents.preparer_logo(b"pas une image") is None


def test_l_attestation_tient_avec_tous_ses_logos() -> None:
    identite = documents.Identite(
        couleur=(227, 24, 55),
        logo=ROUGE,
        theme=ROUGE,
        porteur=documents.Logo("Yasal Santé", ROUGE),
        partenaires=tuple(documents.Logo(f"Partenaire {n}", BLANC) for n in range(4)),
    )
    a = documents.Attestation(
        numero="AT-1-ABCDEF12", emetteur="Yasal Santé", benevole="Awa Diarra",
        campagne="Le Relais Rouge", reference="CA-1", debut=None, fin=None, commune="Bamako",
        participation={"formation": {"missions": 1}, "terrain": {"missions": 2, "heures": 4},
                       "direct": {"missions": 0}, "publications": 3},
        emise_le=date(2026, 12, 7), identite=identite,
        verification="https://campagnes.exemple.ml/verifier/AT-1-ABCDEF12",
    )  # fmt: skip
    lu = PdfReader(BytesIO(documents.attestation_pdf(a)))
    assert len(lu.pages) == 1  # tout tient sur une page
    assert "En partenariat avec" in lu.pages[0].extract_text()


def test_chaque_modele_du_kit_se_dessine() -> None:
    habillage = kit.Habillage(
        nom="Le Relais Rouge", couleur=(227, 24, 55), slogan="Mettre fin au sida.",
        logo=ROUGE, theme=ROUGE, porteur=documents.Logo("Yasal Santé", BLANC),
    )  # fmt: skip
    for code, modele in kit.MODELES.items():
        for variante in kit.VARIANTES:
            octets = kit.png(code, replace(habillage, variante=variante, ligne1="Infirmière"))
            with Image.open(BytesIO(octets)) as image:
                assert image.size == modele.taille and image.mode == "RGBA"
    # Sans aucun logo, les initiales remplacent le symbole.
    assert kit.png("badge", kit.Habillage(nom="Mains propres", couleur=(23, 122, 74)))
    assert mots_dieses.du_nom("Le Relais Rouge") == "#RelaisRouge"
    assert kit.propre("  Bonjour\n\x00tout   le monde ") == "Bonjour tout le monde"


async def test_le_kit_de_la_campagne(app: FastAPI, client: AsyncClient) -> None:
    ca = await lancer(client, await campagne(client, nom="Le Relais Rouge"))
    ref = ca["reference"]
    await nommer_editeur(client)
    awa, _ = await benevole(client, 20, [ref])

    modeles = await ok(await client.get(f"{API}/campagnes/{ref}/kit", headers=awa))
    assert modeles["mot_diese"] == "#RelaisRouge"
    assert {m["code"] for m in modeles["modeles"]} == set(kit.MODELES)
    assert len(kit.MODELES) >= 16 and all(m["famille"] for m in modeles["modeles"])

    image = await client.get(
        f"{API}/campagnes/{ref}/kit/bandeau-story.png",
        params={"variante": "sombre", "ligne1": "Infirmière", "ligne2": "Le test"},
        headers=awa,
    )
    assert image.status_code == 200 and image.headers["content-type"] == "image/png"
    with Image.open(BytesIO(image.content)) as ouverte:
        assert ouverte.size == (1080, 1920)
    inconnu = await client.get(f"{API}/campagnes/{ref}/kit/affiche.png", headers=awa)
    assert inconnu.status_code == 404
    variante = await client.get(
        f"{API}/campagnes/{ref}/kit/badge.png", params={"variante": "fluo"}, headers=awa
    )
    assert variante.status_code == 422
    trop_long = await client.get(
        f"{API}/campagnes/{ref}/kit/badge.png", params={"ligne1": "x" * 200}, headers=awa
    )
    assert trop_long.status_code == 422

    archive = await client.get(f"{API}/campagnes/{ref}/kit.zip", headers=awa)
    assert archive.status_code == 200
    with zipfile.ZipFile(BytesIO(archive.content)) as zip_:
        noms = zip_.namelist()
        assert "LISEZ-MOI.txt" in noms
        assert len(noms) == 1 + len(kit.MODELES) * len(kit.VARIANTES)
        assert "#RelaisRouge" in zip_.read("LISEZ-MOI.txt").decode()

    # Une campagne où le bénévole n'a pas de rôle reste inconnue.
    autre = await campagne(client, nom="Autre campagne")
    assert (
        await client.get(f"{API}/campagnes/{autre['reference']}/kit", headers=awa)
    ).status_code == 404


async def test_un_seul_mot_diese_par_campagne(client: AsyncClient) -> None:
    ca = await campagne(client)
    assert ca["identite"]["mot_diese"] == "#ParlonsVIH"  # tiré du nom, tant que rien n'est choisi
    choisi = await ok(
        await client.put(
            f"{API}/campagnes/{ca['reference']}/identite",
            headers=PROPRIETAIRE,
            json={"mot_diese": "#relais rouge", "revision_attendue": ca["revision"]},
        )
    )
    assert choisi["identite"]["mot_diese"] == "#RelaisRouge"
    lu = await ok(await client.get(f"{API}/campagnes/{ca['reference']}/kit", headers=PROPRIETAIRE))
    assert lu["mot_diese"] == "#RelaisRouge"
