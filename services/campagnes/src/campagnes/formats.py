"""Reconnaître pour quels réseaux un support est fait, et pour quel jour, sans rien cocher.

Une vidéo verticale sert à la fois TikTok, les Reels, les stories et le statut WhatsApp : on la
dépose une fois. Le format se lit dans les dimensions du fichier (largeur et hauteur, mesurées
sur le serveur ou par le navigateur), puis le nom affine : « Instagram-Facebook_STORY_… » garde
les stories d'Instagram et de Facebook parmi ce que permet une image verticale. Un nom qui ne dit
rien, ou qui contredit les dimensions, laisse les dimensions décider.

Le jour se lit dans le chemin : « J16_Mer-16-dec_… », « 2026-12-16 », « 16-12 ». Un numéro de
jour seul (« J16 ») se compte depuis le début de la campagne.

Ce ne sont que des propositions : le pilotage les voit dans un tableau et corrige d'un clic.
"""

import re
import struct
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from typing import BinaryIO

from PIL import Image, UnidentifiedImageError

from campagnes.referentiel import cibles_admises

CIBLES = cibles_admises()

FORMES = {
    "verticale": "Vertical (9:16)",
    "portrait": "Portrait (4:5)",
    "carree": "Carré (1:1)",
    "horizontale": "Horizontal (16:9)",
}

# Ce que chaque forme permet, par nature de fichier, dans l'ordre du catalogue.
_VIDEO = {
    "verticale": [
        "facebook:reel", "facebook:story", "instagram:reel", "instagram:story", "whatsapp:statut",
        "snapchat:story", "snapchat:spotlight", "tiktok:video", "youtube:short",
    ],
    "portrait": ["facebook:video", "instagram:reel", "linkedin:video", "x:video"],
    "carree": ["facebook:video", "instagram:reel", "linkedin:video", "x:video"],
    "horizontale": ["facebook:video", "youtube:video", "linkedin:video", "x:video"],
}  # fmt: skip
_IMAGE = {
    "verticale": ["facebook:story", "instagram:story", "whatsapp:statut", "snapchat:story"],
    "portrait": ["facebook:publication", "instagram:publication"],
    "carree": ["facebook:publication", "instagram:publication"],
    "horizontale": ["facebook:publication", "linkedin:publication", "x:publication"],
}
_PDF = ["linkedin:publication"]

# Les mots d'un nom de fichier qui désignent un réseau.
_MOTS_RESEAUX = {
    "facebook": "facebook", "fb": "facebook", "instagram": "instagram", "insta": "instagram",
    "ig": "instagram", "whatsapp": "whatsapp", "wa": "whatsapp", "tiktok": "tiktok",
    "youtube": "youtube", "yt": "youtube", "linkedin": "linkedin", "snapchat": "snapchat",
    "snap": "snapchat", "twitter": "x",
}  # fmt: skip
# Ceux qui désignent un format. « reels » ou « shorts » disent aussi le réseau.
_MOTS_FORMATS = {
    "story": "story", "stories": "story", "statut": "statut", "status": "statut",
    "statuts": "statut", "reel": "reel", "reels": "reel", "short": "short", "shorts": "short",
    "carrousel": "publication", "carousel": "publication", "post": "publication",
    "publication": "publication", "document": "publication", "spotlight": "spotlight",
}  # fmt: skip
_COUVERTURE = {"couverture", "cover", "miniature", "vignette", "thumbnail"}

_MOIS = {
    "jan": 1, "janv": 1, "janvier": 1, "fev": 2, "fevr": 2, "fevrier": 2, "mars": 3,
    "avr": 4, "avril": 4, "mai": 5, "juin": 6, "juil": 7, "juillet": 7, "aout": 8,
    "sep": 9, "sept": 9, "septembre": 9, "oct": 10, "octobre": 10, "nov": 11, "novembre": 11,
    "dec": 12, "decembre": 12,
}  # fmt: skip
_DATE_ISO = re.compile(r"(?<!\d)(20\d\d)[-_.](\d{1,2})[-_.](\d{1,2})(?!\d)")
# « 16-12 » ou « 16.12.2026 » : deux chiffres chacun, pour ne pas lire « 1-2 » (une diapositive).
_DATE_CHIFFRES = re.compile(r"(?<!\d)(\d{2})[-_.](\d{2})(?:[-_.](20\d\d))?(?!\d)")
_DATE_MOIS = re.compile(r"(?<!\d)(\d{1,2})[-_ .]?([a-z]+)")
_NUMERO_JOUR = re.compile(r"(?:^|[^a-z0-9])(?:j|jour)[-_ ]?(\d{1,3})(?![0-9])")


@dataclass(frozen=True)
class Analyse:
    """Ce qui se lit d'un fichier : sa forme, ce qu'elle permet, ce que le nom en garde, le jour."""

    forme: str | None
    compatibles: list[str]
    cibles: list[str]
    jour: date | None = None
    couverture: bool = False
    mots: list[str] = field(default_factory=list)


def _sans_accents(texte: str) -> str:
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in decompose if not unicodedata.combining(c)).lower()


def mots(chemin: str) -> list[str]:
    """Les mots d'un nom ou d'un chemin, en minuscules et sans accents."""
    return [m for m in re.split(r"[^a-z0-9]+", _sans_accents(chemin)) if m]


def forme(largeur: int | None, hauteur: int | None) -> str | None:
    if not largeur or not hauteur or largeur <= 0 or hauteur <= 0:
        return None
    rapport = largeur / hauteur
    if rapport < 0.7:
        return "verticale"
    if rapport < 0.9:
        return "portrait"
    if rapport <= 1.1:
        return "carree"
    return "horizontale"


def _dans_l_ordre(cibles: set[str]) -> list[str]:
    return [c for c in CIBLES if c in cibles]


def compatibles(type_mime: str, la_forme: str | None) -> list[str]:
    """Les réseaux et formats que permet un fichier de cette nature et de cette forme."""
    if type_mime == "application/pdf":
        return list(_PDF)
    if la_forme is None:
        return []
    if type_mime.startswith("video/"):
        return _dans_l_ordre(set(_VIDEO[la_forme]))
    if type_mime.startswith("image/"):
        return _dans_l_ordre(set(_IMAGE[la_forme]))
    return []


def _selon_le_nom(possibles: list[str], les_mots: list[str]) -> list[str]:
    """Garde, parmi les possibles, ce que le nom désigne ; tout, si le nom ne dit rien d'utile."""
    reseaux = {_MOTS_RESEAUX[m] for m in les_mots if m in _MOTS_RESEAUX}
    formats = {_MOTS_FORMATS[m] for m in les_mots if m in _MOTS_FORMATS}
    if "reels" in les_mots:
        reseaux |= {"instagram", "facebook"}
    if "shorts" in les_mots:
        reseaux.add("youtube")
    gardes = possibles
    if reseaux:
        # « TikTok-Reels » : TikTok en vidéo, et les Reels d'Instagram et de Facebook.
        par_reseau = [c for c in gardes if c.split(":")[0] in reseaux]
        gardes = par_reseau or gardes
    if formats:
        par_format = [c for c in gardes if c.split(":")[1] in formats]
        # Un format nommé n'efface pas un réseau nommé qui ne l'a pas (TikTok n'a que la vidéo).
        reseaux_du_format = {c.split(":")[0] for c in par_format}
        gardes = [
            c for c in gardes if c in par_format or c.split(":")[0] not in reseaux_du_format
        ] if par_format else gardes  # fmt: skip
    return gardes


def _annee_proche(jour: int, mois: int, reperes: list[date]) -> date | None:
    """La date de ce jour et de ce mois la plus proche des repères (début de la campagne)."""
    candidates = []
    for annee in {r.year + d for r in reperes for d in (-1, 0, 1)}:
        try:
            candidates.append(date(annee, mois, jour))
        except ValueError:
            continue
    if not candidates:
        return None
    return min(candidates, key=lambda c: min(abs((c - r).days) for r in reperes))


def jour(chemin: str, debut: date | None, aujourd_hui: date) -> date | None:
    """Le jour de publication que dit un chemin, du dossier le plus proche du fichier au plus
    lointain. « J16 » se compte depuis le début de la campagne (J1 = premier jour)."""
    reperes = [debut] if debut else [aujourd_hui]
    morceaux = [m for m in re.split(r"[\\/]", _sans_accents(chemin)) if m]
    for morceau in reversed(morceaux):
        if trouve := _DATE_ISO.search(morceau):
            try:
                return date(int(trouve[1]), int(trouve[2]), int(trouve[3]))
            except ValueError:
                pass
        for trouve in _DATE_MOIS.finditer(morceau):
            mois = _MOIS.get(trouve[2])
            if mois and (la_date := _annee_proche(int(trouve[1]), mois, reperes)):
                return la_date
        for trouve in _DATE_CHIFFRES.finditer(morceau):
            j, m = int(trouve[1]), int(trouve[2])
            if 1 <= m <= 12 and 1 <= j <= 31:
                if trouve[3]:
                    try:
                        return date(int(trouve[3]), m, j)
                    except ValueError:
                        continue
                if la_date := _annee_proche(j, m, reperes):
                    return la_date
        if debut and (trouve := _NUMERO_JOUR.search(morceau)):
            numero = int(trouve[1])
            if 1 <= numero <= 366:
                return debut + timedelta(days=numero - 1)
    return None


def analyser(
    chemin: str,
    type_mime: str,
    largeur: int | None,
    hauteur: int | None,
    *,
    debut: date | None = None,
    aujourd_hui: date | None = None,
) -> Analyse:
    """Ce que le serveur propose pour un fichier, d'après ses dimensions, son nom et son chemin."""
    la_forme = forme(largeur, hauteur)
    possibles = compatibles(type_mime, la_forme)
    nom = re.split(r"[\\/]", chemin)[-1]
    les_mots = mots(nom.rsplit(".", 1)[0])
    return Analyse(
        forme=la_forme,
        compatibles=possibles,
        cibles=_selon_le_nom(possibles, les_mots),
        jour=jour(chemin, debut, aujourd_hui or date.today()),
        couverture=type_mime.startswith("image/") and bool(_COUVERTURE & set(les_mots)),
        mots=les_mots,
    )


# --- Mesurer un fichier déjà sur le serveur ou en cours de dépôt ---


def dimensions_image(contenu: bytes) -> tuple[int, int] | None:
    try:
        with Image.open(BytesIO(contenu)) as image:
            return image.width, image.height
    except (UnidentifiedImageError, OSError):
        return None


_CONTENEURS = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts"}


def _boites(flux: BinaryIO, fin: int) -> list[tuple[bytes, int, int]]:
    """Les boîtes MP4 d'un niveau : (type, début du contenu, fin)."""
    trouvees = []
    while flux.tell() + 8 <= fin:
        debut = flux.tell()
        entete = flux.read(8)
        if len(entete) < 8:
            break
        taille, genre = struct.unpack(">I4s", entete)
        contenu = debut + 8
        if taille == 1:
            grande = flux.read(8)
            if len(grande) < 8:
                break
            taille = struct.unpack(">Q", grande)[0]
            contenu += 8
        elif taille == 0:
            taille = fin - debut
        if taille < 8 or debut + taille > fin:
            break
        trouvees.append((genre, contenu, debut + taille))
        flux.seek(debut + taille)
    return trouvees


def _piste_video(flux: BinaryIO, debut: int, fin: int) -> tuple[int, int] | None:
    """Dans une piste (« trak ») : ses dimensions si c'est une vidéo, rotation comprise."""
    flux.seek(debut)
    boites = {g: (d, f) for g, d, f in _boites(flux, fin)}
    if b"tkhd" not in boites or b"mdia" not in boites:
        return None
    # La nature de la piste est dans mdia/hdlr : « vide » pour une vidéo.
    flux.seek(boites[b"mdia"][0])
    for genre, d, _f in _boites(flux, boites[b"mdia"][1]):
        if genre == b"hdlr":
            flux.seek(d + 8)
            if flux.read(4) != b"vide":
                return None
    d, f = boites[b"tkhd"]
    flux.seek(d)
    tkhd = flux.read(f - d)
    version = tkhd[0] if tkhd else 0
    decalage = 4 + (32 if version == 1 else 20) + 8 + 2 + 2 + 2 + 2
    if len(tkhd) < decalage + 36 + 8:
        return None
    a, b = struct.unpack(">ii", tkhd[decalage : decalage + 8])
    largeur, hauteur = struct.unpack(">II", tkhd[decalage + 36 : decalage + 44])
    largeur, hauteur = largeur >> 16, hauteur >> 16
    if not largeur or not hauteur:
        return None
    # Une vidéo filmée au téléphone est souvent enregistrée couchée, avec un quart de tour.
    if a == 0 and abs(b) == 0x10000:
        largeur, hauteur = hauteur, largeur
    return largeur, hauteur


def dimensions_video(chemin: Path) -> tuple[int, int] | None:
    """Les dimensions affichées d'une vidéo MP4, lues dans ses en-têtes (sans la décoder)."""
    try:
        with chemin.open("rb") as flux:
            fin = chemin.stat().st_size
            pile = [(0, fin)]
            while pile:
                debut, fin_niveau = pile.pop()
                flux.seek(debut)
                for genre, d, f in _boites(flux, fin_niveau):
                    if genre == b"trak":
                        if trouve := _piste_video(flux, d, f):
                            return trouve
                    elif genre in _CONTENEURS:
                        pile.append((d, f))
    except (OSError, struct.error):
        return None
    return None
