"""Les fichiers d'une campagne : supports à diffuser, scripts, quiz, logos, preuves en totaux.

Ils sont déposés par le pilotage seulement. Le type se lit dans le contenu du fichier, jamais
dans son nom : image (PNG, JPEG, WebP), PDF, audio (MP3, M4A, Ogg) ou vidéo MP4. Une image est
réencodée : elle ne garde aucune métadonnée (position, appareil, auteur). Rien n'est servi par
une adresse publique : chaque lecture passe par l'API, qui vérifie le rôle.

Une vidéo peut porter une miniature (une image, nettoyée comme les autres) : rangée à part, elle
suit sa vidéo. Les vidéos et leurs miniatures s'effacent un jour après la clôture de la campagne
(`entretien.effacer_les_videos`), pour ne pas remplir le disque.

Un fichier ne se relit pas tout seul : celui qui dépose atteste que les personnes qu'on y voit
ont accepté d'y apparaître, et qu'il ne contient ni liste de personnes ni information de santé sur
une personne. Une vidéo tournée avec des intervenants, leur visage à l'écran, est donc admise.
"""

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from uuid import UUID

from PIL import Image, ImageOps, UnidentifiedImageError

from campagnes.config import ParametresCampagnes
from campagnes.models import Fichier, ReleveDigital

PIXELS_MAX = 50_000_000
ATTESTATION = (
    "Les personnes qu'on voit dans ce fichier (intervenants, équipe) ont accepté d'y apparaître. "
    "Il ne contient ni liste de noms ou feuille de présence, ni information de santé sur une "
    "personne."
)
TYPES_ADMIS = "image (PNG, JPEG, WebP), PDF, audio (MP3, M4A, Ogg) ou vidéo MP4"
_VIDEO = (b"isom", b"iso2", b"iso5", b"iso6", b"mp41", b"mp42", b"avc1", b"M4V ", b"MSNV", b"dash")
_AUDIO = (b"M4A ", b"M4B ")
_NOM_STOCKE = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\.[a-z0-9]{2,5}")


class FichierRefuse(ValueError):
    """Le fichier n'est pas d'un type admis, ou n'est pas lisible."""


@dataclass(frozen=True)
class Reconnu:
    extension: str
    type_mime: str
    contenu: bytes


def _nature(debut: bytes) -> tuple[str, str] | None:
    """L'extension et le type, d'après les premiers octets."""
    if debut.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image/png"
    if debut.startswith(b"\xff\xd8\xff"):
        return "jpg", "image/jpeg"
    if debut[:4] == b"RIFF" and debut[8:12] == b"WEBP":
        return "webp", "image/webp"
    if debut.startswith(b"%PDF-"):
        return "pdf", "application/pdf"
    if debut.startswith(b"OggS"):
        return "ogg", "audio/ogg"
    if debut[4:8] == b"ftyp":
        marque = debut[8:12]
        if marque in _AUDIO:
            return "m4a", "audio/mp4"
        if marque in _VIDEO:
            return "mp4", "video/mp4"
        return None
    if debut.startswith(b"ID3") or (
        len(debut) > 1 and debut[0] == 0xFF and (debut[1] & 0xE0) == 0xE0
    ):
        return "mp3", "audio/mpeg"
    return None


def _image_nette(contenu: bytes, extension: str) -> bytes:
    """L'image vérifiée, redressée et réencodée dans son format, sans aucune métadonnée."""
    try:
        with Image.open(BytesIO(contenu)) as controle:
            if controle.width * controle.height > PIXELS_MAX:
                raise FichierRefuse("Image trop grande : 50 millions de pixels au plus.")
            controle.verify()
        with Image.open(BytesIO(contenu)) as originale:
            image: Image.Image = ImageOps.exif_transpose(originale)
            sortie = BytesIO()
            if extension == "jpg":
                image.convert("RGB").save(sortie, "JPEG", quality=90, optimize=True)
            elif extension == "png":
                if image.mode not in ("RGB", "RGBA", "L", "LA", "P"):
                    image = image.convert("RGBA")
                image.save(sortie, "PNG", optimize=True)
            else:
                image.save(sortie, "WEBP", quality=90, method=4)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise FichierRefuse("Cette image n'est pas lisible.") from exc
    return sortie.getvalue()


def nature(debut: bytes) -> tuple[str, str] | None:
    """L'extension et le type d'un fichier, lus dans ses 16 premiers octets."""
    return _nature(debut[:16])


def est_video(type_mime: str) -> bool:
    return type_mime.startswith("video/")


def reconnaitre(contenu: bytes) -> Reconnu:
    """Le type du fichier, lu dans son contenu ; une image revient nettoyée."""
    nature = _nature(contenu[:16])
    if nature is None:
        raise FichierRefuse(f"Type de fichier non admis. Déposez : {TYPES_ADMIS}.")
    extension, type_mime = nature
    if type_mime.startswith("image/"):
        contenu = _image_nette(contenu, extension)
    return Reconnu(extension, type_mime, contenu)


def nom_propre(nom: str, extension: str) -> str:
    """Un nom d'affichage sûr : sans chemin, sans caractère de contrôle, avec la bonne
    extension. « ../../Affiche (v2).PNG » devient « Affiche (v2).png »."""
    base = unicodedata.normalize("NFC", nom).replace("\\", "/").rsplit("/", 1)[-1]
    base = "".join(c for c in base if c.isprintable() and c not in '<>:"|?*').strip(" .")
    racine = base.rsplit(".", 1)[0] if "." in base else base
    racine = re.sub(r"\s+", " ", racine).strip()[:150] or "fichier"
    return f"{racine}.{extension}"


def empreinte(contenu: bytes) -> str:
    return hashlib.sha256(contenu).hexdigest()


def dossier(parametres: ParametresCampagnes) -> Path:
    """Le dossier des fichiers, hors de toute adresse publique."""
    return Path(parametres.dossier_fichiers).resolve()


def chemin(dossier: Path, fichier: Fichier) -> Path:
    """Où le fichier est rangé : un dossier par campagne, un nom tiré de son identifiant (jamais
    du nom donné par la personne)."""
    return dossier / str(fichier.campagne_id) / f"{fichier.id}.{fichier.extension}"


def chemin_capture(dossier: Path, releve: ReleveDigital) -> Path | None:
    """Où est rangée la capture d'un relevé : avec les fichiers de sa campagne."""
    if releve.capture_id is None:
        return None
    return dossier / str(releve.campagne_id) / f"{releve.capture_id}.{releve.capture_extension}"


def reconnaitre_capture(contenu: bytes) -> Reconnu:
    """Une capture d'écran : une image seulement, nettoyée de ses métadonnées."""
    nature = _nature(contenu[:16])
    if nature is None or not nature[1].startswith("image/"):
        raise FichierRefuse("Une capture est une image : PNG, JPEG ou WebP.")
    return reconnaitre(contenu)


def reconnaitre_miniature(contenu: bytes) -> Reconnu:
    """La miniature d'une vidéo : une image seulement, nettoyée de ses métadonnées."""
    nature_ = _nature(contenu[:16])
    if nature_ is None or not nature_[1].startswith("image/"):
        raise FichierRefuse("Une miniature est une image : PNG, JPEG ou WebP.")
    return reconnaitre(contenu)


def partiel(cible: Path) -> Path:
    """Le fichier en cours d'écriture : renommé en `cible` une fois complet."""
    return cible.with_suffix(cible.suffix + ".partiel")


def ecrire(dossier: Path, fichier: Fichier, contenu: bytes) -> None:
    ecrire_a(chemin(dossier, fichier), contenu)


def ecrire_a(cible: Path, contenu: bytes) -> None:
    cible.parent.mkdir(parents=True, exist_ok=True)
    en_cours = partiel(cible)
    en_cours.write_bytes(contenu)
    en_cours.replace(cible)


def retirer(dossier: Path, chemins: list[Path]) -> None:
    """Efface des fichiers du disque (après l'enregistrement de leur suppression en base)."""
    for cible in chemins:
        if dossier in cible.parents:
            cible.unlink(missing_ok=True)


def orphelins(dossier: Path, connus: dict[UUID, set[str]]) -> list[Path]:
    """Les fichiers du disque qu'aucune ligne ne cite : un dépôt interrompu, une campagne
    supprimée. `connus` : par campagne, les noms de fichier attendus."""
    perdus: list[Path] = []
    if not dossier.is_dir():
        return perdus
    for sous_dossier in dossier.iterdir():
        if not sous_dossier.is_dir():
            continue
        try:
            attendus = connus.get(UUID(sous_dossier.name), set())
        except ValueError:
            continue  # pas un dossier de campagne : on n'y touche pas
        for cible in sous_dossier.iterdir():
            a_nous = _NOM_STOCKE.fullmatch(cible.name) or cible.name.endswith(".partiel")
            if cible.is_file() and cible.name not in attendus and a_nous:
                perdus.append(cible)
    return perdus
