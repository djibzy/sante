"""Photos des produits envoyées par l'équipe, souvent depuis un téléphone.

Chaque photo est vérifiée (vraie image JPEG, PNG ou WebP), redressée selon l'orientation du
téléphone, réduite à 1600 pixels et réencodée en WebP : le fichier servi ne garde aucune
métadonnée (position GPS, modèle de téléphone) et pèse quelques dizaines de kilo-octets.
"""

from base64 import b64encode
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError

from socle.ids import uuid7
from socle.simulation import SCHEMA as SIMULATION

FORMATS = {"JPEG", "PNG", "WEBP", "MPO"}  # MPO : JPEG de certains téléphones
PIXELS_MAX = 40_000_000
COTE_MAX = 1600
SOUS_DOSSIER = "produits"

# Bannières : elles peuvent être animées (GIF ou WebP animé, venus d'une IA d'animation).
FORMATS_BANNIERE = FORMATS | {"GIF"}
IMAGES_MAX = 200  # 6 secondes à 15 images par seconde laissent de la marge
POIDS_MAX_BANNIERE = 1_500_000  # après conversion : une bannière ne doit pas ralentir la page
SUFFIXE_FIXE = "-fixe"


class PhotoRefusee(ValueError):
    """Le fichier n'est pas une photo exploitable."""


def convertir(contenu: bytes) -> bytes:
    """La photo vérifiée, redressée, réduite et réencodée en WebP, sans aucune métadonnée."""
    try:
        with Image.open(BytesIO(contenu)) as controle:
            if controle.format not in FORMATS:
                raise PhotoRefusee("Envoyez une photo JPEG, PNG ou WebP")
            if controle.width * controle.height > PIXELS_MAX:
                raise PhotoRefusee("Photo trop grande : 40 millions de pixels au plus")
            controle.verify()
        with Image.open(BytesIO(contenu)) as originale:
            redressee: Image.Image = ImageOps.exif_transpose(originale)
            if redressee.mode in ("RGBA", "LA", "P"):
                image = Image.new("RGB", redressee.size, (255, 255, 255))
                rgba = redressee.convert("RGBA")
                image.paste(rgba, mask=rgba.getchannel("A"))
            else:
                image = redressee.convert("RGB")
            image.thumbnail((COTE_MAX, COTE_MAX), Image.Resampling.LANCZOS)
            sortie = BytesIO()
            image.save(sortie, "WEBP", quality=82, method=4)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise PhotoRefusee("Ce fichier n'est pas une photo lisible") from exc
    return sortie.getvalue()


def _a_plat(image: Image.Image) -> Image.Image:
    """L'image en RVB sur fond blanc (la transparence n'a pas de sens dans une bannière)."""
    if image.mode in ("RGBA", "LA", "P", "PA"):
        fond = Image.new("RGB", image.size, (255, 255, 255))
        rgba = image.convert("RGBA")
        fond.paste(rgba, mask=rgba.getchannel("A"))
        return fond
    return image.convert("RGB")


def convertir_banniere(contenu: bytes) -> tuple[bytes, bytes]:
    """La bannière en WebP (animée si l'originale l'est) et sa première image, fixe.

    L'animation est gardée image par image, avec ses durées, réduite à 1600 pixels et sans
    métadonnée. Un résultat de plus de 1,5 Mo est refusé.
    """
    try:
        with Image.open(BytesIO(contenu)) as controle:
            if controle.format not in FORMATS_BANNIERE:
                raise PhotoRefusee("Envoyez une image JPEG, PNG, WebP ou GIF")
            images = getattr(controle, "n_frames", 1)
            if images > IMAGES_MAX:
                raise PhotoRefusee(f"Animation trop longue : {IMAGES_MAX} images au plus")
            if controle.width * controle.height * images > PIXELS_MAX * 4:
                raise PhotoRefusee("Animation trop grande : réduisez sa taille ou sa durée")
            if controle.width * controle.height > PIXELS_MAX:
                raise PhotoRefusee("Image trop grande : 40 millions de pixels au plus")
            controle.verify()
        with Image.open(BytesIO(contenu)) as originale:
            if getattr(originale, "n_frames", 1) == 1:
                seule = _a_plat(ImageOps.exif_transpose(originale))
                seule.thumbnail((COTE_MAX, COTE_MAX), Image.Resampling.LANCZOS)
                sortie = BytesIO()
                seule.save(sortie, "WEBP", quality=82, method=4)
                return sortie.getvalue(), sortie.getvalue()
            vues: list[Image.Image] = []
            durees: list[int] = []
            for vue in ImageSequence.Iterator(originale):
                plate = _a_plat(vue)
                plate.thumbnail((COTE_MAX, COTE_MAX), Image.Resampling.LANCZOS)
                vues.append(plate)
                durees.append(max(int(vue.info.get("duration", 100) or 100), 20))
            animee = BytesIO()
            vues[0].save(
                animee,
                "WEBP",
                save_all=True,
                append_images=vues[1:],
                duration=durees,
                loop=0,
                quality=75,
                method=4,
            )
            premiere = BytesIO()
            vues[0].save(premiere, "WEBP", quality=82, method=4)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise PhotoRefusee("Ce fichier n'est pas une image lisible") from exc
    if animee.tell() > POIDS_MAX_BANNIERE:
        raise PhotoRefusee(
            "Animation trop lourde après conversion (1,5 Mo au plus) : "
            "raccourcissez-la ou baissez le nombre d'images par seconde"
        )
    return animee.getvalue(), premiere.getvalue()


def prefixe_public(dossier: Path) -> str:
    """Les photos de la simulation ont leur dossier, donc leur adresse (boutique.simulation)."""
    return "/medias/simulation" if dossier.name == SIMULATION else "/medias"


def adresse_fixe(adresse: str) -> str:
    """L'adresse de la première image fixe d'une bannière (/medias/produits/…-fixe.webp)."""
    return adresse.removesuffix(".webp") + SUFFIXE_FIXE + ".webp"


def enregistrer_banniere(contenu: bytes, dossier: Path) -> str:
    """Enregistre la bannière et sa première image fixe ; renvoie l'adresse de la bannière."""
    animee, fixe = convertir_banniere(contenu)
    cible = dossier / SOUS_DOSSIER
    cible.mkdir(parents=True, exist_ok=True)
    nom = str(uuid7())
    (cible / f"{nom}.webp").write_bytes(animee)
    (cible / f"{nom}{SUFFIXE_FIXE}.webp").write_bytes(fixe)
    return f"{prefixe_public(dossier)}/{SOUS_DOSSIER}/{nom}.webp"


def enregistrer(contenu: bytes, dossier: Path) -> str:
    """Enregistre la photo et renvoie son adresse publique (/medias/produits/….webp)."""
    webp = convertir(contenu)
    cible = dossier / SOUS_DOSSIER
    cible.mkdir(parents=True, exist_ok=True)
    nom = f"{uuid7()}.webp"
    (cible / nom).write_bytes(webp)
    return f"{prefixe_public(dossier)}/{SOUS_DOSSIER}/{nom}"


def adresse_empreinte(contenu: bytes) -> str:
    """Adresse d'une photo importée, tirée de son contenu : la même photo garde la même adresse,
    et un fichier importé deux fois ne la met pas deux fois sur l'article."""
    return f"/medias/{SOUS_DOSSIER}/{sha256(contenu).hexdigest()[:40]}.webp"


def enregistrer_unique(contenu: bytes, dossier: Path) -> str:
    """Comme ``enregistrer``, à l'adresse donnée par ``adresse_empreinte``."""
    adresse = adresse_empreinte(contenu)
    cible = dossier / SOUS_DOSSIER / adresse.rsplit("/", 1)[1]
    if not cible.exists():
        webp = convertir(contenu)
        cible.parent.mkdir(parents=True, exist_ok=True)
        provisoire = cible.with_name(f"{uuid7()}.tmp")  # jamais de photo à moitié écrite
        provisoire.write_bytes(webp)
        provisoire.replace(cible)
    return adresse


def vignette(contenu: bytes, cote: int = 112) -> str | None:
    """Petite image à montrer avant d'enregistrer (data:), ou None si la photo est illisible."""
    try:
        with Image.open(BytesIO(contenu)) as originale:
            if originale.format not in FORMATS or originale.width * originale.height > PIXELS_MAX:
                return None
            originale.draft("RGB", (cote * 2, cote * 2))  # JPEG : décodé en petit, bien plus vite
            petite = _a_plat(ImageOps.exif_transpose(originale))
            petite.thumbnail((cote, cote))
            sortie = BytesIO()
            petite.save(sortie, "WEBP", quality=70)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        return None
    return "data:image/webp;base64," + b64encode(sortie.getvalue()).decode()
