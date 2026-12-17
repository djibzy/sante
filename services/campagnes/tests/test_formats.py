"""Un dossier se dépose sans tri : le format et le chemin de chaque fichier proposent ses réseaux
et son jour ; un fichier envoyé deux fois n'est gardé qu'une fois ; les supports déjà déposés
sans réseau se rattrapent."""

import struct
from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image

from campagnes import formats

from .aides import (
    API,
    PROPRIETAIRE,
    benevole,
    campagne,
    compte,
    habiliter,
    journal,
    lancer,
    nommer_editeur,
    ok,
)


def _boite(genre: bytes, contenu: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(contenu), genre) + contenu


def mp4(
    largeur: int, hauteur: int, *, quart_de_tour: bool = False, a_la_fin: bool = False
) -> bytes:
    """Une vidéo MP4 réduite à ses en-têtes : une piste vidéo de ces dimensions."""
    matrice = (
        (0, 0x10000, 0, -0x10000, 0, 0, 0, 0, 0x40000000)
        if quart_de_tour
        else (0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)
    )
    tkhd = (
        b"\x00\x00\x00\x03" + b"\x00" * 20 + b"\x00" * 16
        + struct.pack(">9i", *matrice) + struct.pack(">II", largeur << 16, hauteur << 16)
    )  # fmt: skip
    hdlr = b"\x00" * 8 + b"vide" + b"\x00" * 12 + b"Video\x00"
    son = _boite(
        b"trak",
        _boite(b"tkhd", tkhd)
        + _boite(b"mdia", _boite(b"hdlr", b"\x00" * 8 + b"soun" + b"\x00" * 13)),
    )
    image = _boite(b"trak", _boite(b"tkhd", tkhd) + _boite(b"mdia", _boite(b"hdlr", hdlr)))
    moov = _boite(b"moov", son + image)
    ftyp = _boite(b"ftyp", b"mp42\x00\x00\x00\x00mp42isom")
    mdat = _boite(b"mdat", b"\x00" * 256)
    return ftyp + (mdat + moov if a_la_fin else moov + mdat)


def png(largeur: int, hauteur: int, couleur: tuple[int, int, int] = (200, 30, 30)) -> bytes:
    sortie = BytesIO()
    Image.new("RGB", (largeur, hauteur), couleur).save(sortie, "PNG")
    return sortie.getvalue()


def test_la_forme_dit_les_reseaux_et_le_nom_les_affine() -> None:
    debut = date(2026, 12, 1)

    def lire(chemin: str, type_mime: str, largeur: int | None, hauteur: int | None) -> Any:
        return formats.analyser(chemin, type_mime, largeur, hauteur, debut=debut)

    # Une vidéo verticale sans nom parlant : tout ce que permet le 9:16.
    nue = lire("clip.mp4", "video/mp4", 1080, 1920)
    assert nue.forme == "verticale"
    assert {"tiktok:video", "instagram:reel", "facebook:reel", "youtube:short",
            "whatsapp:statut", "instagram:story"} <= set(nue.cibles)  # fmt: skip
    # Le nom garde ce qu'il désigne : TikTok, les Reels, le statut WhatsApp.
    nommee = lire(
        "S3/J16_Mer-16-dec_VIH/TikTok-Reels-Facebook-WhatsApp_VIDEO_VIH_40s.mp4", "video/mp4",
        1080, 1920,
    )  # fmt: skip
    assert nommee.cibles == ["facebook:reel", "instagram:reel", "whatsapp:statut", "tiktok:video"]
    assert nommee.jour == date(2026, 12, 16)
    # Une image verticale : stories et statuts ; le nom choisit.
    story = lire("Instagram-Facebook_STORY_1-Question.png", "image/png", 1080, 1920)
    assert story.cibles == ["facebook:story", "instagram:story"]
    statut = lire("WhatsApp_STATUT_2-Reponse.png", "image/png", 1080, 1920)
    assert statut.cibles == ["whatsapp:statut"]
    # 4:5 et carré : les fils Instagram et Facebook ; horizontal : Facebook, LinkedIn, YouTube.
    assert lire("carrousel_1-sur-6.png", "image/png", 1080, 1350).cibles == [
        "facebook:publication", "instagram:publication",
    ]  # fmt: skip
    assert lire("annonce.mp4", "video/mp4", 1920, 1080).cibles == [
        "facebook:video", "youtube:video", "linkedin:video", "x:video",
    ]  # fmt: skip
    assert lire("LinkedIn_DOCUMENT.pdf", "application/pdf", None, None).cibles == [
        "linkedin:publication"
    ]
    # Un nom qui contredit la forme ne vide pas la proposition : la forme décide.
    assert lire("linkedin.png", "image/png", 1080, 1920).cibles == formats.compatibles(
        "image/png", "verticale"
    )
    # Un son, ou une image qu'on ne sait pas mesurer : rien de proposé (pour tous).
    assert lire("spot.mp3", "audio/mpeg", None, None).cibles == []
    # Une couverture se reconnaît à son nom.
    assert lire("Instagram_COUVERTURE-REEL.png", "image/png", 1080, 1920).couverture


def test_le_jour_se_lit_dans_le_chemin() -> None:
    debut, auj = date(2026, 12, 1), date(2026, 12, 15)
    jour = formats.jour
    assert jour("Semaine 3/J18_Ven-18-dec_Accueillir/a.png", debut, auj) == date(2026, 12, 18)
    assert jour("Semaine 3/J22_Mar-22-dec_Qui/a.png", debut, auj) == date(2026, 12, 22)
    assert jour("2027-01-04/a.png", debut, auj) == date(2027, 1, 4)
    assert jour("04-01/a.png", debut, auj) == date(2027, 1, 4)  # l'année la plus proche
    # « J5 » seul : cinquième jour de la campagne.
    assert jour("J5/a.png", debut, auj) == date(2026, 12, 5)
    assert jour("J5/a.png", None, auj) is None
    # Une diapositive « 1-sur-6 » ou une durée « 40s » ne sont pas des dates.
    assert jour("_A-DEPOSER/carrousel_1-sur-6.png", debut, auj) is None
    assert jour("video_40s_voix-IA.mp4", debut, auj) is None


def test_les_dimensions_d_une_video_se_lisent_dans_ses_en_tetes(tmp_path: Path) -> None:
    for nom, octets, attendu in [
        ("verticale.mp4", mp4(1080, 1920), (1080, 1920)),
        ("fin.mp4", mp4(1920, 1080, a_la_fin=True), (1920, 1080)),
        # Filmée au téléphone : enregistrée couchée avec un quart de tour.
        ("telephone.mp4", mp4(1920, 1080, quart_de_tour=True), (1080, 1920)),
        ("abimee.mp4", b"\x00\x00\x00\x18ftypmp42" + b"\xff" * 40, None),
    ]:
        chemin = tmp_path / nom
        chemin.write_bytes(octets)
        assert formats.dimensions_video(chemin) == attendu, nom


async def _deposer(
    client: AsyncClient, ref: str, nom: str, octets: bytes, type_mime: str, **donnees: Any
) -> Any:
    reponse = await client.post(
        f"{API}/campagnes/{ref}/fichiers",
        headers=PROPRIETAIRE,
        files={"fichier": (nom.rsplit("/", 1)[-1], octets, type_mime)},
        data={"atteste": "true", "detecter": "true", "une_fois": "true", "chemin": nom, **donnees},
    )
    assert reponse.status_code in (200, 201), reponse.text
    return reponse.json() | {"statut": reponse.status_code}


async def test_un_dossier_se_depose_sans_rien_cocher(client: AsyncClient, app: FastAPI) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    dossier = "Semaine 3/J16_Mer-16-dec_VIH"

    # Avant l'envoi : le tableau des propositions, d'après ce que le navigateur a mesuré.
    analyse = await ok(
        await client.post(
            f"{API}/campagnes/{ref}/fichiers/analyse",
            headers=PROPRIETAIRE,
            json={"fichiers": [
                {"chemin": f"{dossier}/WhatsApp_STATUT_1.png", "type": "image/png",
                 "largeur": 1080, "hauteur": 1920},
                {"chemin": "J3/LinkedIn_DOCUMENT.pdf", "type": "application/pdf"},
            ]},
        )
    )  # fmt: skip
    statut, pdf = analyse["fichiers"]
    assert statut["cibles"] == ["whatsapp:statut"] and statut["jour"] == "2026-12-16"
    assert statut["libelle_forme"] == "Vertical (9:16)"
    assert "instagram:story" in statut["compatibles"]
    assert pdf["cibles"] == ["linkedin:publication"] and pdf["jour"] == "2026-12-03"

    # Le dépôt mesure lui-même : une vidéo verticale, sans case cochée.
    video = await _deposer(
        client, ref, f"{dossier}/TikTok-Reels_VIDEO_VIH.mp4", mp4(1080, 1920), "video/mp4"
    )
    assert video["statut"] == 201 and video["deja_depose"] is False
    assert video["largeur"] == 1080 and video["hauteur"] == 1920
    assert video["cibles"] == ["facebook:reel", "instagram:reel", "tiktok:video"]
    assert video["jour"] == "2026-12-16"
    # Des cases cochées l'emportent sur la détection.
    choisie = await _deposer(
        client, ref, f"{dossier}/story.png", png(108, 192), "image/png",
        cibles=["snapchat:story"],
    )  # fmt: skip
    assert choisie["cibles"] == ["snapchat:story"] and choisie["jour"] == "2026-12-16"

    # Le même fichier, déposé de nouveau depuis un autre dossier : gardé une fois.
    copie = await _deposer(
        client, ref, "_A-DEPOSER/1_Videos/TikTok-Reels_VIDEO_VIH.mp4", mp4(1080, 1920),
        "video/mp4",
    )  # fmt: skip
    assert copie["statut"] == 200 and copie["deja_depose"] and copie["id"] == video["id"]
    lus = await ok(await client.get(f"{API}/campagnes/{ref}/fichiers", headers=PROPRIETAIRE))
    assert len(lus["fichiers"]) == 2


async def test_les_supports_deja_deposes_se_rattrapent(client: AsyncClient, app: FastAPI) -> None:
    ca = await campagne(client)
    ref = ca["reference"]
    # Déposés comme avant : sans réseau, sans détection.
    anciens = {}
    for nom, octets, type_mime in [
        ("WhatsApp_STATUT_1.png", png(108, 192), "image/png"),
        ("carrousel_1-sur-6.png", png(108, 135, (0, 90, 200)), "image/png"),
        ("clip.mp4", mp4(1920, 1080), "video/mp4"),
    ]:
        anciens[nom] = await ok(
            await client.post(
                f"{API}/campagnes/{ref}/fichiers",
                headers=PROPRIETAIRE,
                files={"fichier": (nom, octets, type_mime)},
                data={"atteste": "true"},
            ),
            201,
        )
        assert anciens[nom]["cibles"] == [] and anciens[nom]["jour"] is None

    # Le rattrapage les mesure et propose ; rien n'est encore enregistré.
    propositions = await ok(
        await client.get(f"{API}/campagnes/{ref}/fichiers/rattrapage", headers=PROPRIETAIRE)
    )
    par_nom = {p["nom"]: p for p in propositions["fichiers"]}
    assert par_nom["WhatsApp_STATUT_1.png"]["cibles"] == ["whatsapp:statut"]
    assert par_nom["carrousel_1-sur-6.png"]["forme"] == "portrait"
    assert par_nom["clip.mp4"]["largeur"] == 1920
    assert "youtube:video" in par_nom["clip.mp4"]["cibles"]

    # Le tableau vérifié s'enregistre d'un coup, corrections comprises.
    corps = {"fichiers": [
        {"id": p["id"], "cibles": p["cibles"], "jour": "2026-12-16",
         "revision_attendue": p["revision"]}
        for p in propositions["fichiers"]
    ]}  # fmt: skip
    corps["fichiers"][0]["cibles"] = ["whatsapp:statut", "instagram:story"]
    regles = await ok(
        await client.post(
            f"{API}/campagnes/{ref}/fichiers/reglages", headers=PROPRIETAIRE, json=corps
        )
    )
    assert regles == {"regles": 3}
    lus = await ok(await client.get(f"{API}/campagnes/{ref}/fichiers", headers=PROPRIETAIRE))
    assert all(f["jour"] == "2026-12-16" and f["cibles"] for f in lus["fichiers"])
    statut = next(f for f in lus["fichiers"] if f["nom"] == "WhatsApp_STATUT_1.png")
    assert statut["cibles"] == ["instagram:story", "whatsapp:statut"]
    assert statut["largeur"] == 108
    assert "fichier.regle" in await journal(app)
    restants = await ok(
        await client.get(f"{API}/campagnes/{ref}/fichiers/rattrapage", headers=PROPRIETAIRE)
    )
    assert restants["fichiers"] == []

    # Une révision dépassée : rien n'est enregistré, pas même les autres.
    refus = await client.post(
        f"{API}/campagnes/{ref}/fichiers/reglages", headers=PROPRIETAIRE, json=corps
    )
    assert refus.status_code == 409

    # Renvoyer un ancien fichier complète ce qui lui manquait, sans rien écraser.
    nouvelle = await ok(
        await client.post(
            f"{API}/campagnes/{ref}/fichiers",
            headers=PROPRIETAIRE,
            files={"fichier": ("logo.png", png(300, 300, (1, 2, 3)), "image/png")},
            data={"atteste": "true"},
        ),
        201,
    )
    renvoi = await _deposer(
        client, ref, "J20_Dim-20-dec/logo.png", png(300, 300, (1, 2, 3)), "image/png"
    )
    assert renvoi["deja_depose"] and renvoi["id"] == nouvelle["id"]
    assert renvoi["jour"] == "2026-12-20"
    assert renvoi["cibles"] == ["facebook:publication", "instagram:publication"]
    assert renvoi["revision"] == nouvelle["revision"] + 1
    # Le même visuel rangé ailleurs (un logo, puis un support) : deux fichiers distincts.
    logo = await _deposer(
        client, ref, "logo.png", png(300, 300, (1, 2, 3)), "image/png", categorie="identite"
    )
    assert logo["statut"] == 201 and not logo["deja_depose"] and logo["id"] != nouvelle["id"]


async def test_un_partenaire_voit_les_reseaux_de_son_kit(client: AsyncClient) -> None:
    """« Nouvelle publication » : chaque fichier ajouté au kit montre les réseaux qui l'acceptent,
    pour un partenaire aussi. Un bénévole n'y a pas accès."""
    await nommer_editeur(client)
    ca = await lancer(client, await campagne(client))
    ref = ca["reference"]
    structure = await ok(
        await client.post(f"{API}/structures", json={"nom": "Centre Kènèya"}, headers=PROPRIETAIRE),
        201,
    )
    partenaire = compte(40, "Centre Kènèya")
    await habiliter(client, partenaire, "partenaire", campagnes=[ref], structure_id=structure["id"])
    corps = {"fichiers": [
        {"chemin": "clip.mp4", "type": "video/mp4", "largeur": 1920, "hauteur": 1080},
        {"chemin": "affiche.png", "type": "image/png", "largeur": 1080, "hauteur": 1080},
    ]}  # fmt: skip
    analyse = await ok(
        await client.post(f"{API}/campagnes/{ref}/fichiers/analyse", headers=partenaire, json=corps)
    )
    clip, affiche = analyse["fichiers"]
    # Une vidéo horizontale ne va pas sur TikTok ; une affiche carrée, sur Facebook et Instagram.
    assert "tiktok:video" not in clip["compatibles"] and "youtube:video" in clip["compatibles"]
    assert affiche["cibles"] == ["facebook:publication", "instagram:publication"]

    awa, _ = await benevole(client, 10, [ref])
    refus = await client.post(f"{API}/campagnes/{ref}/fichiers/analyse", headers=awa, json=corps)
    assert refus.status_code == 403
