"""Les images des questions et les explications parlées, gardées dans la base.

Une image est vérifiée, redressée, réduite à 1200 pixels et réencodée en WebP : elle ne garde ni
position ni modèle de téléphone. Un son est reconnu à ses premiers octets et gardé tel quel. Jamais
la photo ni la voix d'un malade : c'est écrit à l'écran, et le professionnel de santé relit."""

from datetime import datetime, timedelta
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from formation.models import Media, Question

POIDS_MAX = 5_000_000
POIDS_MAX_SON = 2_000_000
PIXELS_MAX = 40_000_000
COTE_MAX = 1200
FORMATS = {"JPEG", "PNG", "WEBP", "MPO"}  # MPO : JPEG de certains téléphones
ABANDON = timedelta(days=2)


class MediaRefuse(ValueError):
    """Le fichier n'est ni une image ni un son exploitable."""


def _son(contenu: bytes) -> str | None:
    if contenu.startswith(b"OggS"):
        return "audio/ogg"
    if contenu[4:8] == b"ftyp" and contenu[8:12] in (b"M4A ", b"M4B ", b"mp42", b"isom", b"dash"):
        return "audio/mp4"
    if contenu.startswith(b"\x1aE\xdf\xa3"):  # enregistré dans Chrome
        return "audio/webm"
    # Deux octets à 1 puis la couche III : un MP3 sans étiquette, et pas une image JPEG (FF D8).
    if contenu.startswith(b"ID3") or (
        len(contenu) > 1 and contenu[0] == 0xFF and contenu[1] & 0xE6 == 0xE2
    ):
        return "audio/mpeg"
    return None


def _image(contenu: bytes) -> bytes:
    try:
        with Image.open(BytesIO(contenu)) as controle:
            if controle.format not in FORMATS:
                raise MediaRefuse("Envoyez une image JPEG, PNG ou WebP, ou un son MP3, M4A ou Ogg")
            if controle.width * controle.height > PIXELS_MAX:
                raise MediaRefuse("Image trop grande : 40 millions de pixels au plus")
            controle.verify()
        with Image.open(BytesIO(contenu)) as originale:
            rgba = ImageOps.exif_transpose(originale).convert("RGBA")
        image = Image.new("RGB", rgba.size, (255, 255, 255))
        image.paste(rgba, mask=rgba.getchannel("A"))
        image.thumbnail((COTE_MAX, COTE_MAX), Image.Resampling.LANCZOS)
        sortie = BytesIO()
        image.save(sortie, "WEBP", quality=80, method=4)
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise MediaRefuse(
            "Fichier illisible : envoyez une image JPEG, PNG ou WebP, ou un son MP3, M4A ou Ogg"
        ) from exc
    return sortie.getvalue()


def preparer(contenu: bytes) -> tuple[str, bytes]:
    if len(contenu) > POIDS_MAX:
        raise MediaRefuse("Fichier trop lourd : 5 Mo au plus pour une image")
    son = _son(contenu)
    if son is None:
        return "image/webp", _image(contenu)
    if len(contenu) > POIDS_MAX_SON:
        raise MediaRefuse("Son trop lourd : 2 Mo au plus, environ deux minutes")
    return son, contenu


async def nettoyer(session: AsyncSession, instant: datetime) -> int:
    """Efface ce qu'aucune question ne montre plus : un dépôt abandonné, un brouillon supprimé."""
    utilise = (
        select(Question.id)
        .where(
            (Question.image_id == Media.id)
            | (Question.audio_id == Media.id)
            | (Question.audio_bambara_id == Media.id)
        )
        .exists()
    )
    effaces = await session.scalars(
        delete(Media)
        .where(Media.cree_le < instant - ABANDON, ~utilise)
        .returning(Media.id)
        .execution_options(synchronize_session=False)
    )
    return len(effaces.all())
