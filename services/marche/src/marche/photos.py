"""Photos des boutiques et des produits, souvent prises au téléphone : vérifiées, redressées,
réduites et réencodées en WebP. Le fichier servi ne garde aucune métadonnée (lieu, appareil)."""

from io import BytesIO
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from marche.config import ParametresMarche
from socle.ids import uuid7

FORMATS = {"JPEG", "PNG", "WEBP", "MPO"}  # MPO : JPEG de certains téléphones
PIXELS_MAX = 40_000_000
COTE_MAX = 1200


class PhotoRefusee(ValueError):
    pass


def convertir(contenu: bytes) -> bytes:
    try:
        with Image.open(BytesIO(contenu)) as originale:
            if originale.format not in FORMATS:
                raise PhotoRefusee("Envoyez une photo JPEG, PNG ou WebP")
            if originale.width * originale.height > PIXELS_MAX:
                raise PhotoRefusee("Photo trop grande : 40 millions de pixels au plus")
            rgba = ImageOps.exif_transpose(originale).convert("RGBA")
        image = Image.new("RGB", rgba.size, (255, 255, 255))
        image.paste(rgba, mask=rgba.getchannel("A"))
        image.thumbnail((COTE_MAX, COTE_MAX), Image.Resampling.LANCZOS)
        sortie = BytesIO()
        image.save(sortie, "WEBP", quality=80, method=4)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise PhotoRefusee("Ce fichier n'est pas une photo lisible") from exc
    return sortie.getvalue()


def enregistrer(contenu: bytes, parametres: ParametresMarche) -> str:
    dossier = Path(parametres.dossier_medias)
    webp = convertir(contenu)
    dossier.mkdir(parents=True, exist_ok=True)
    nom = f"{uuid7()}.webp"
    (dossier / nom).write_bytes(webp)
    return f"{parametres.adresse_medias}/{nom}"


async def recevoir(fichier: UploadFile, parametres: ParametresMarche) -> str:
    """Enregistre la photo envoyée ; renvoie son adresse (/medias/….webp)."""
    contenu = await fichier.read(parametres.taille_max_photo + 1)
    if len(contenu) > parametres.taille_max_photo:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Photo trop lourde : 8 Mo au plus")
    try:
        return await run_in_threadpool(enregistrer, contenu, parametres)
    except PhotoRefusee as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


def supprimer(adresse: str, parametres: ParametresMarche) -> None:
    """Efface un fichier d'ici ; une photo de Bibou (adresse complète) n'est pas à nous."""
    if adresse.startswith("/medias/"):
        (Path(parametres.dossier_medias) / Path(adresse).name).unlink(missing_ok=True)
