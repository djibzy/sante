"""Une photo de diplôme reçue : vérifiée, redressée, réduite et réencodée en JPEG. Elle perd ainsi
toute métadonnée (position, appareil) et tout contenu caché. Pas de PDF : il peut porter des
scripts, et une photo suffit."""

from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

PIXELS_MAX = 50_000_000
COTE_MAX = 2200  # assez pour lire un tampon et un numéro
FORMATS = ("JPEG", "PNG", "WEBP")


class PhotoRefusee(ValueError):
    pass


def nettoyer(contenu: bytes) -> bytes:
    try:
        with Image.open(BytesIO(contenu), formats=FORMATS) as originale:
            if originale.width * originale.height > PIXELS_MAX:
                raise PhotoRefusee("Photo trop grande : 50 millions de pixels au plus.")
            image: Image.Image = ImageOps.exif_transpose(originale).convert("RGB")
            image.thumbnail((COTE_MAX, COTE_MAX))
            propre = Image.new("RGB", image.size)
            propre.paste(image)
            sortie = BytesIO()
            propre.save(sortie, "JPEG", quality=85)
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise PhotoRefusee("Ce fichier n'est pas une photo lisible (JPEG, PNG ou WebP).") from exc
    return sortie.getvalue()
