"""Bannières animées : l'animation est gardée, sa première image aussi, le poids est borné."""

import os
from io import BytesIO
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image

from boutique import photos

from .test_equipe import GERANT
from .test_photos import photo


def animation(
    images: int = 12,
    taille: tuple[int, int] = (800, 160),
    format_: str = "GIF",
    bruit: bool = False,
) -> bytes:
    vues = []
    for i in range(images):
        if bruit:
            vue = Image.frombytes("RGB", taille, os.urandom(taille[0] * taille[1] * 3))
        else:
            vue = Image.new("RGB", taille, (16, 0, 208))
            vue.paste((245, 166, 35), (i * 20, 40, i * 20 + 60, 120))
        vues.append(vue)
    tampon = BytesIO()
    vues[0].save(tampon, format_, save_all=True, append_images=vues[1:], duration=80, loop=0)
    return tampon.getvalue()


@pytest.mark.parametrize("format_", ["GIF", "WEBP"])
def test_l_animation_est_gardee(format_: str) -> None:
    animee, fixe = photos.convertir_banniere(animation(format_=format_))
    with Image.open(BytesIO(animee)) as sortie:
        assert sortie.format == "WEBP"
        assert sortie.n_frames == 12
        sortie.seek(1)
        sortie.load()
        assert sortie.info.get("duration") == 80
        assert "exif" not in sortie.info
    with Image.open(BytesIO(fixe)) as premiere:
        assert premiere.format == "WEBP" and getattr(premiere, "n_frames", 1) == 1


def test_une_image_fixe_reste_fixe() -> None:
    animee, fixe = photos.convertir_banniere(photo(taille=(1600, 320)))
    assert animee == fixe
    gif_fixe = BytesIO()
    Image.new("RGB", (320, 1200), (16, 0, 208)).save(gif_fixe, "GIF")
    animee, fixe = photos.convertir_banniere(gif_fixe.getvalue())
    assert animee == fixe


def test_trop_lourde_ou_trop_longue_est_refusee() -> None:
    with pytest.raises(photos.PhotoRefusee, match="trop lourde"):
        photos.convertir_banniere(animation(images=20, taille=(1600, 320), bruit=True))
    with pytest.raises(photos.PhotoRefusee, match="trop longue"):
        photos.convertir_banniere(
            animation(images=photos.IMAGES_MAX + 1, taille=(60, 12), bruit=True)
        )


def test_un_gif_reste_refuse_pour_les_photos_de_produit() -> None:
    with pytest.raises(photos.PhotoRefusee):
        photos.convertir(animation())


async def test_une_banniere_animee_publiee(app: FastAPI, client: AsyncClient) -> None:
    adresse = "/api/v1/admin/bannieres"
    banniere = (
        await client.post(
            adresse, json={"titre": "Campagne", "lien": "/rayons/campagnes"}, headers=GERANT
        )
    ).json()
    envoi = await client.post(
        f"{adresse}/{banniere['id']}/image",
        files={"fichier": ("b.gif", animation(), "image/gif")},
        headers=GERANT,
    )
    assert envoi.status_code == 200, envoi.text
    vue = (await client.get("/api/v1/vitrine")).json()["bannieres"][0]
    assert vue["image_fixe"] == vue["image"].removesuffix(".webp") + "-fixe.webp"
    dossier = Path(app.state.parametres.dossier_medias)
    for adresse_image in (vue["image"], vue["image_fixe"]):
        assert (dossier / adresse_image.removeprefix("/medias/")).is_file()
        assert (await client.get(adresse_image)).status_code == 200
