"""Le kit de la campagne : des modèles d'habillage pour les photos et les vidéos des bénévoles et
des créateurs de contenus (cadres, bandeaux, carton de fin, badge), dessinés à la volée aux
couleurs de la campagne, avec son logo et les textes que chacun adapte.

Chaque modèle est une image PNG, transparente là où la photo ou la vidéo doit se voir : on la
pose par-dessus dans CapCut, l'éditeur de TikTok, de Reels ou de WhatsApp. Les textes et logos
restent dans la zone sûre des formats verticaux (x 72–930, y 220–1480 sur 1080 × 1920), que
les boutons des applications ne recouvrent pas.

Rien n'est gardé : l'image est refaite à chaque demande, à partir de l'identité de la campagne.
"""

import re
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from functools import lru_cache
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

from campagnes import documents
from socle import polices

Couleur = tuple[int, int, int]
ENCRE: Couleur = (20, 20, 20)
PAPIER: Couleur = (247, 243, 236)
BLANC: Couleur = (255, 255, 255)
LIGNE_MAX = 60


@dataclass(frozen=True)
class Habillage:
    """Ce qu'un modèle reprend de la campagne, et ce que la personne a adapté."""

    nom: str
    couleur: Couleur
    slogan: str = ""
    logo: bytes | None = None  # le logo de la campagne
    theme: bytes | None = None  # le symbole du thème (le ruban), posé en blanc dans la pastille
    porteur: documents.Logo | None = None
    ligne1: str = ""
    ligne2: str = ""
    variante: str = "couleur"  # « couleur », « sombre » ou « clair »


@dataclass(frozen=True)
class Modele:
    code: str
    titre: str
    usage: str
    taille: tuple[int, int]
    ligne1: str  # ce que la première ligne dit (aide du formulaire)
    ligne2: str
    dessiner: Callable[[Habillage], Image.Image] = field(repr=False)
    famille: str = ""  # le groupe où il se range à l'écran (photos, vidéos, publications…)


# --- Outils de dessin -----------------------------------------------------------------------


@lru_cache(maxsize=64)
def _police(taille: int, gras: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(polices.GRASSE if gras else polices.REGULIERE), taille)


def _ajustee(
    texte: str, largeur: int, taille: int, gras: bool = True, minimum: int = 18
) -> ImageFont.FreeTypeFont:
    """La plus grande police (au plus `taille`) où le texte tient sur `largeur`."""
    while taille > minimum:
        police = _police(taille, gras)
        if police.getlength(texte) <= largeur:
            return police
        taille -= 2
    return _police(minimum, gras)


def _texte(
    dessin: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    texte: str,
    largeur: int,
    taille: int,
    couleur: Couleur,
    *,
    gras: bool = True,
    ancre: str = "la",
) -> None:
    if texte:
        dessin.text(xy, texte, font=_ajustee(texte, largeur, taille, gras), fill=couleur,
                    anchor=ancre)  # fmt: skip


@lru_cache(maxsize=16)
def _ouvrir(image: bytes | None) -> Image.Image | None:
    """Le logo sans ses marges transparentes ; rien s'il ne se lit pas. Gardé en mémoire : un
    kit entier reprend les mêmes logos des dizaines de fois (l'image rendue n'est jamais
    modifiée, seulement copiée)."""
    if not image:
        return None
    prepare = documents.preparer_logo(image)
    if prepare is None:
        return None
    with Image.open(BytesIO(prepare[0])) as ouverte:
        return ouverte.convert("RGBA")


def _silhouette(image: Image.Image, couleur: Couleur) -> Image.Image:
    """Le logo d'une seule couleur (le ruban rouge, en blanc sur une pastille rouge)."""
    pleine = Image.new("RGBA", image.size, (*couleur, 255))
    pleine.putalpha(image.getchannel("A"))
    return pleine


def _coller(fond: Image.Image, logo: Image.Image, boite: tuple[int, int, int, int]) -> None:
    """Pose le logo, centré, dans la boîte (gauche, haut, largeur, hauteur)."""
    x, y, largeur, hauteur = boite
    copie = logo.copy()
    copie.thumbnail((largeur, hauteur), Image.Resampling.LANCZOS)
    fond.alpha_composite(
        copie, (x + (largeur - copie.width) // 2, y + (hauteur - copie.height) // 2)
    )


def _teintes(h: Habillage) -> tuple[Couleur, Couleur, Couleur]:
    """Fond, texte et accent des blocs, selon la variante choisie."""
    if h.variante == "sombre":
        return ENCRE, BLANC, h.couleur
    if h.variante == "clair":
        return PAPIER, ENCRE, h.couleur
    return h.couleur, BLANC, ENCRE


def _initiales(nom: str) -> str:
    mots = [m for m in re.split(r"\W+", nom) if m and m.lower() not in {"le", "la", "les", "de"}]
    return "".join(m[0] for m in mots[:2]).upper() or "•"


def _pastille(fond: Image.Image, h: Habillage, centre: tuple[int, int], rayon: int) -> None:
    """Une pastille à la couleur de la campagne, avec le symbole du thème en blanc (ou le logo
    sur fond blanc, ou les initiales)."""
    dessin = ImageDraw.Draw(fond)
    x, y = centre
    fond_, texte, _ = _teintes(h)
    theme = _ouvrir(h.theme)
    logo = _ouvrir(h.logo)
    if theme is None and logo is not None:
        dessin.ellipse((x - rayon, y - rayon, x + rayon, y + rayon), fill=BLANC)
        cote = int(rayon * 1.3)
        _coller(fond, logo, (x - cote // 2, y - cote // 2, cote, cote))
        return
    dessin.ellipse((x - rayon, y - rayon, x + rayon, y + rayon), fill=fond_)
    if theme is not None:
        cote = int(rayon * 1.15)
        _coller(fond, _silhouette(theme, texte), (x - cote // 2, y - cote // 2, cote, cote))
    else:
        _texte(dessin, (x, y), _initiales(h.nom), int(rayon * 1.2), int(rayon * 0.9), texte,
               ancre="mm")  # fmt: skip


def _plaque_logo(
    fond: Image.Image, logo: Image.Image, boite: tuple[int, int, int, int], marge: int
) -> None:
    """Le logo sur une plaque blanche arrondie : il se lit sur n'importe quel fond."""
    x, y, largeur, hauteur = boite
    copie = logo.copy()
    copie.thumbnail((largeur - 2 * marge, hauteur - 2 * marge), Image.Resampling.LANCZOS)
    plaque_l = copie.width + 2 * marge
    gauche = x + (largeur - plaque_l) // 2
    ImageDraw.Draw(fond).rounded_rectangle(
        (gauche, y, gauche + plaque_l, y + hauteur), radius=marge, fill=BLANC
    )
    if documents.est_clair(copie):  # un logo blanc, foncé pour se voir sur la plaque
        copie = _silhouette(copie, ENCRE)
    fond.alpha_composite(copie, (gauche + marge, y + (hauteur - copie.height) // 2))


def hashtag(nom: str) -> str:
    """« Le Relais Rouge » → « #RelaisRouge »."""
    mots = [m for m in re.split(r"[^\w]+", nom) if m and m.lower() not in {"le", "la", "les"}]
    return "#" + "".join(m[:1].upper() + m[1:] for m in mots) if mots else ""


# --- Les modèles ----------------------------------------------------------------------------


def _cadre_story(h: Habillage) -> Image.Image:
    """Story, Reels, TikTok : une étiquette en haut, la signature en bas, le reste libre."""
    fond = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    dessin = ImageDraw.Draw(fond)
    bloc, texte, _ = _teintes(h)
    titre = h.nom.upper()
    police = _ajustee(titre, 700, 56)
    largeur = int(police.getlength(titre)) + 150
    dessin.rounded_rectangle((72, 226, 72 + largeur, 306), radius=40, fill=bloc)
    _pastille(fond, h, (112, 266), 26)
    dessin.text((150, 266), titre, font=police, fill=texte, anchor="lm")
    # En bas, la signature sur une plaque, pour se lire sur une vidéo claire comme sombre.
    sombre = h.variante == "sombre"
    plaque, ecrit = (ENCRE, BLANC) if sombre else (BLANC, ENCRE)
    ligne1 = (h.ligne1 or hashtag(h.nom)).upper()
    ligne2 = h.ligne2 or "Je passe le relais"
    police1 = _ajustee(ligne1, 700, 30)
    police2 = _ajustee(ligne2, 700, 40, gras=False)
    largeur = int(max(police1.getlength(ligne1), police2.getlength(ligne2))) + 170
    voile = Image.new("RGBA", fond.size, (0, 0, 0, 0))
    ImageDraw.Draw(voile).rounded_rectangle(
        (72, 1350, 72 + largeur, 1472), radius=61, fill=(*plaque, 235)
    )
    fond.alpha_composite(voile)
    _pastille(fond, replace(h, variante="couleur" if h.variante != "couleur" else h.variante),
              (133, 1411), 43)  # fmt: skip
    dessin.text((196, 1368), ligne1, font=police1, fill=ecrit)
    dessin.text((196, 1406), ligne2, font=police2, fill=ecrit)
    return fond


def _cadre_carre(h: Habillage) -> Image.Image:
    """Publication carrée : un cadre épais, un bandeau en bas avec le logo et le slogan."""
    fond = Image.new("RGBA", (1080, 1080), (0, 0, 0, 0))
    dessin = ImageDraw.Draw(fond)
    bloc, texte, _ = _teintes(h)
    dessin.rectangle((0, 0, 1079, 1079), outline=bloc, width=28)
    dessin.rectangle((0, 900, 1080, 1080), fill=bloc)
    logo = _ouvrir(h.logo)
    gauche = 60
    if logo is not None:
        _plaque_logo(fond, logo, (48, 924, 260, 132), 16)
        gauche = 340
    else:
        _pastille(fond, h, (110, 990), 56)
        gauche = 190
    _texte(dessin, (gauche, 940), (h.ligne1 or h.nom).upper(), 1020 - gauche, 50, texte)
    _texte(dessin, (gauche, 1004), h.ligne2 or h.slogan or hashtag(h.nom), 1020 - gauche, 36,
           texte, gras=False)  # fmt: skip
    return fond


def _bandeau_video(h: Habillage) -> Image.Image:
    """Vidéo horizontale (YouTube, Facebook) : un bandeau bas, pour nommer qui parle."""
    fond = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    dessin = ImageDraw.Draw(fond)
    bloc, texte, accent = _teintes(h)
    ligne1 = h.ligne1 or "Prénom Nom"
    ligne2 = h.ligne2 or "Bénévole · " + h.nom
    police1 = _ajustee(ligne1, 1000, 60)
    police2 = _ajustee(ligne2, 1000, 38, gras=False)
    largeur = int(max(police1.getlength(ligne1), police2.getlength(ligne2))) + 260
    dessin.rectangle((96, 840, 96 + largeur, 990), fill=bloc)
    dessin.rectangle((96, 990, 96 + largeur, 1000), fill=accent)
    _pastille(fond, h, (176, 915), 52)
    dessin.text((256, 872), ligne1, font=police1, fill=texte)
    dessin.text((256, 942), ligne2, font=police2, fill=texte)
    return fond


def _bandeau_story(h: Habillage) -> Image.Image:
    """Vidéo verticale : le rôle de qui parle et le thème, comme les bandeaux d'intervenants."""
    fond = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    dessin = ImageDraw.Draw(fond)
    bloc, texte, _ = _teintes(h)
    ligne1 = (h.ligne1 or "Bénévole").upper()
    ligne2 = h.ligne2 or h.slogan or h.nom
    police1 = _ajustee(ligne1, 700, 32)
    police2 = _ajustee(ligne2, 700, 44, gras=False)
    largeur = int(max(police1.getlength(ligne1), police2.getlength(ligne2))) + 170
    dessin.rounded_rectangle((72, 1350, 72 + largeur, 1476), radius=63, fill=bloc)
    # La pastille ressort sur le bandeau : claire sur un bandeau foncé, et inversement.
    _pastille(fond, replace(h, variante="couleur" if h.variante == "clair" else "clair"),
              (135, 1413), 45)  # fmt: skip
    dessin.text((200, 1366), ligne1, font=police1, fill=texte)
    dessin.text((200, 1408), ligne2, font=police2, fill=texte)
    return fond


def _carton_fin(h: Habillage) -> Image.Image:
    """La dernière image d'une vidéo : le nom de la campagne, le slogan, qui la porte."""
    bloc, texte, accent = _teintes(h)
    fond = Image.new("RGBA", (1080, 1920), (*bloc, 255))
    dessin = ImageDraw.Draw(fond)
    y = 300
    theme = _ouvrir(h.theme)
    logo = _ouvrir(h.logo)
    if theme is not None:
        _coller(fond, _silhouette(theme, texte), (440, y, 200, 240))
        y += 300
    elif logo is not None:
        _plaque_logo(fond, logo, (240, y, 600, 260), 30)
        y += 320
    mots = h.nom.upper().split()
    lignes = [" ".join(mots[: len(mots) // 2 + len(mots) % 2]), " ".join(mots[len(mots) // 2 +
              len(mots) % 2:])] if len(mots) > 2 else [h.nom.upper()]  # fmt: skip
    for rang, ligne in enumerate(lignes):
        couleur = texte if rang == 0 or h.variante != "couleur" else accent
        couleur = accent if rang == 1 and h.variante != "couleur" else couleur
        _texte(dessin, (540, y), ligne, 900, 170, couleur, ancre="mt")
        y += 190
    y += 30
    if h.ligne1 or h.slogan:
        _texte(dessin, (540, y), h.ligne1 or h.slogan, 900, 54, texte, ancre="mt")
        y += 100
    etiquette = h.ligne2 or hashtag(h.nom)
    if etiquette:
        police = _ajustee(etiquette, 760, 60)
        largeur = int(police.getlength(etiquette)) + 90
        dessin.rounded_rectangle(
            (540 - largeur // 2, y, 540 + largeur // 2, y + 90), radius=45,
            fill=BLANC if h.variante != "clair" else h.couleur,
        )  # fmt: skip
        dessin.text((540, y + 45), etiquette, font=police, anchor="mm",
                    fill=h.couleur if h.variante != "clair" else BLANC)  # fmt: skip
        y += 150
    porteur = _ouvrir(h.porteur.image) if h.porteur else None
    if porteur is not None:
        _texte(dessin, (540, y), "UNE CAMPAGNE", 600, 30, texte, ancre="mt")
        _plaque_logo(fond, porteur, (290, y + 55, 500, 120), 24)
    elif h.porteur and h.porteur.nom:
        _texte(dessin, (540, y), f"Une campagne {h.porteur.nom}", 900, 36, texte, ancre="mt")
    return fond


def _badge(h: Habillage) -> Image.Image:
    """Un autocollant rond pour WhatsApp ou une photo de profil : « Je participe »."""
    fond = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    dessin = ImageDraw.Draw(fond)
    bloc, texte, _ = _teintes(h)
    dessin.ellipse((24, 24, 1000, 1000), fill=BLANC)
    dessin.ellipse((52, 52, 972, 972), fill=bloc)
    theme = _ouvrir(h.theme)
    logo = _ouvrir(h.logo)
    if theme is not None:
        _coller(fond, _silhouette(theme, texte), (412, 150, 200, 240))
    elif logo is not None:
        _plaque_logo(fond, logo, (312, 170, 400, 200), 20)
    _texte(dessin, (512, 450), (h.ligne1 or "Je participe").upper(), 760, 110, texte, ancre="mt")
    _texte(dessin, (512, 600), h.ligne2 or hashtag(h.nom), 700, 64, texte, ancre="mt")
    _texte(dessin, (512, 720), h.nom, 560, 44, texte, gras=False, ancre="mt")
    return fond


def _couper(texte: str, police: ImageFont.FreeTypeFont, largeur: int) -> list[str]:
    """Le texte en lignes qui tiennent sur `largeur`."""
    lignes: list[str] = []
    for mot in texte.split():
        essai = f"{lignes[-1]} {mot}" if lignes else mot
        if lignes and police.getlength(essai) <= largeur:
            lignes[-1] = essai
        else:
            lignes.append(mot)
    return lignes


def _paragraphe(
    dessin: ImageDraw.ImageDraw,
    texte: str,
    centre_x: int,
    haut: int,
    largeur: int,
    hauteur_max: int,
    taille: int,
    couleur: Couleur,
    gras: bool = True,
) -> int:
    """Un texte de plusieurs lignes, centré, qui rapetisse pour tenir ; rend le bas atteint."""
    while True:
        police = _police(taille, gras)
        lignes = _couper(texte, police, largeur)
        pas = int(taille * 1.2)
        if len(lignes) * pas <= hauteur_max or taille <= 28:
            break
        taille -= 4
    for rang, ligne in enumerate(lignes):
        dessin.text((centre_x, haut + rang * pas), ligne, font=police, fill=couleur, anchor="mt")
    return haut + len(lignes) * pas


def _signature(fond: Image.Image, h: Habillage, centre_x: int, haut: int, texte: Couleur) -> None:
    """« Une campagne » et la structure porteuse, ou le nom de la campagne."""
    dessin = ImageDraw.Draw(fond)
    porteur = _ouvrir(h.porteur.image) if h.porteur else None
    if porteur is not None:
        _texte(dessin, (centre_x, haut), "UNE CAMPAGNE", 500, 26, texte, ancre="mt")
        _plaque_logo(fond, porteur, (centre_x - 200, haut + 44, 400, 96), 18)
    else:
        _texte(dessin, (centre_x, haut), h.nom.upper(), 800, 40, texte, ancre="mt")


def _symbole(
    fond: Image.Image, h: Habillage, boite: tuple[int, int, int, int], couleur: Couleur
) -> None:
    """Le symbole du thème dans la couleur voulue, sinon le logo sur plaque blanche."""
    theme = _ouvrir(h.theme)
    logo = _ouvrir(h.logo)
    if theme is not None:
        _coller(fond, _silhouette(theme, couleur), boite)
    elif logo is not None:
        x, y, largeur, hauteur = boite
        _plaque_logo(
            fond, logo, (x - largeur // 2, y + hauteur // 4, largeur * 2, hauteur // 2), 16
        )


def _cadre_paysage(h: Habillage) -> Image.Image:
    """Photo horizontale (Facebook, WhatsApp) : un cadre fin, le nom en bas, le mot-dièse."""
    fond = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    dessin = ImageDraw.Draw(fond)
    bloc, texte, _ = _teintes(h)
    dessin.rectangle((0, 0, 1919, 1079), outline=bloc, width=22)
    ligne1 = (h.ligne1 or h.nom).upper()
    police = _ajustee(ligne1, 900, 48)
    largeur = int(police.getlength(ligne1)) + 150
    dessin.rounded_rectangle((70, 930, 70 + largeur, 1010), radius=40, fill=bloc)
    _pastille(fond, replace(h, variante="clair" if h.variante != "clair" else "couleur"),
              (112, 970), 28)  # fmt: skip
    dessin.text((152, 970), ligne1, font=police, fill=texte, anchor="lm")
    ligne2 = h.ligne2 or hashtag(h.nom)
    if ligne2:
        police2 = _ajustee(ligne2, 700, 40)
        l2 = int(police2.getlength(ligne2)) + 70
        dessin.rounded_rectangle((1850 - l2, 940, 1850, 1000), radius=30, fill=BLANC)
        dessin.text((1850 - l2 // 2, 970), ligne2, font=police2, fill=ENCRE, anchor="mm")
    return fond


def _cadre_profil(h: Habillage) -> Image.Image:
    """Photo de profil : un anneau à la couleur de la campagne, un message en bas."""
    fond = Image.new("RGBA", (1080, 1080), (0, 0, 0, 0))
    dessin = ImageDraw.Draw(fond)
    bloc, texte, _ = _teintes(h)
    dessin.ellipse((10, 10, 1070, 1070), outline=bloc, width=70)
    ligne1 = (h.ligne1 or "Je participe").upper()
    police = _ajustee(ligne1, 620, 58)
    largeur = int(police.getlength(ligne1)) + 80
    dessin.rounded_rectangle((540 - largeur // 2, 900, 540 + largeur // 2, 1000), radius=50,
                             fill=bloc, outline=BLANC, width=6)  # fmt: skip
    dessin.text((540, 950), ligne1, font=police, fill=texte, anchor="mm")
    _pastille(fond, h, (900, 180), 80)
    ligne2 = h.ligne2 or hashtag(h.nom)
    if ligne2:
        police2 = _ajustee(ligne2, 420, 36)
        l2 = int(police2.getlength(ligne2)) + 50
        dessin.rounded_rectangle((540 - l2 // 2, 1010, 540 + l2 // 2, 1062), radius=26, fill=BLANC)
        dessin.text((540, 1036), ligne2, font=police2, fill=ENCRE, anchor="mm")
    return fond


def _filtre_snapchat(h: Habillage) -> Image.Image:
    """Snapchat (1080 × 2340) : le nom en haut, la phrase en bas, comme le filtre du kit."""
    fond = Image.new("RGBA", (1080, 2340), (0, 0, 0, 0))
    histoire = _cadre_story(h)
    fond.alpha_composite(histoire, (0, 160))
    return fond


def _coin_story(h: Habillage) -> Image.Image:
    """Story : une écharpe en travers du coin haut droit, et le nom en bas."""
    fond = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    bloc, texte, _ = _teintes(h)
    echarpe = Image.new("RGBA", (900, 120), (*bloc, 255))
    _texte(ImageDraw.Draw(echarpe), (450, 60), (h.ligne1 or hashtag(h.nom)).upper(), 560, 52,
           texte, ancre="mm")  # fmt: skip
    tournee = echarpe.rotate(-45, expand=True, resample=Image.Resampling.BICUBIC)
    fond.alpha_composite(tournee, (1080 - tournee.width // 2 - 170, 220 - tournee.height // 2 + 10))
    dessin = ImageDraw.Draw(fond)
    ligne2 = h.ligne2 or h.nom
    police = _ajustee(ligne2, 760, 46)
    largeur = int(police.getlength(ligne2)) + 140
    dessin.rounded_rectangle((540 - largeur // 2, 1390, 540 + largeur // 2, 1476), radius=43,
                             fill=bloc)  # fmt: skip
    dessin.text((540, 1433), ligne2, font=police, fill=texte, anchor="mm")
    return fond


def _carton_ouverture(h: Habillage) -> Image.Image:
    """La première image d'une vidéo : le symbole, le nom de la campagne, une accroche."""
    bloc, texte, accent = _teintes(h)
    fond = Image.new("RGBA", (1080, 1920), (*bloc, 255))
    dessin = ImageDraw.Draw(fond)
    _symbole(fond, h, (390, 420, 300, 380), texte)
    _texte(dessin, (540, 880), h.nom.upper(), 940, 130, texte, ancre="mt")
    _paragraphe(dessin, h.ligne1 or h.slogan or "Écoutez bien.", 540, 1060, 860, 260, 64,
                texte if h.variante == "couleur" else accent)  # fmt: skip
    if h.ligne2:
        _texte(dessin, (540, 1380), h.ligne2.upper(), 860, 40, texte, gras=False, ancre="mt")
    return fond


def _publication_message(h: Habillage) -> Image.Image:
    """Publication Instagram ou Facebook (1080 × 1350) : un message en grand, à partager."""
    bloc, texte, accent = _teintes(h)
    fond = Image.new("RGBA", (1080, 1350), (*bloc, 255))
    dessin = ImageDraw.Draw(fond)
    _symbole(fond, h, (90, 90, 110, 140), texte)
    message = h.ligne1 or h.slogan or "Un message de la campagne, à partager."
    bas = _paragraphe(dessin, f"« {message} »", 540, 330, 900, 560, 92, texte)
    etiquette = h.ligne2 or hashtag(h.nom)
    if etiquette:
        _texte(dessin, (540, bas + 50), etiquette, 860, 52,
               accent if h.variante != "couleur" else BLANC, ancre="mt")  # fmt: skip
    _signature(fond, h, 540, 1150, texte)
    return fond


def _publication_chiffre(h: Habillage) -> Image.Image:
    """Publication carrée : un chiffre en très grand et ce qu'il veut dire."""
    bloc, texte, accent = _teintes(h)
    fond = Image.new("RGBA", (1080, 1080), (*bloc, 255))
    dessin = ImageDraw.Draw(fond)
    chiffre = h.ligne1 or "1er décembre"
    _texte(dessin, (540, 170), chiffre, 940, 260,
           texte if h.variante == "couleur" else accent, ancre="mt")  # fmt: skip
    _paragraphe(dessin, h.ligne2 or "Journée mondiale : faites-vous dépister.", 540, 500, 880,
                260, 64, texte, gras=False)  # fmt: skip
    _texte(dessin, (540, 900), f"{h.nom}  {hashtag(h.nom)}".strip(), 900, 40, texte, ancre="mt")
    return fond


def _banniere(h: Habillage) -> Image.Image:
    """Couverture d'une page ou d'un groupe Facebook (1640 × 624)."""
    bloc, texte, accent = _teintes(h)
    fond = Image.new("RGBA", (1640, 624), (*bloc, 255))
    dessin = ImageDraw.Draw(fond)
    logo = _ouvrir(h.logo)
    gauche = 140
    if logo is not None:
        _plaque_logo(fond, logo, (110, 200, 420, 220), 22)
        gauche = 600
    else:
        _symbole(fond, h, (180, 180, 200, 260), texte)
        gauche = 460
    _texte(dessin, (gauche, 200), (h.ligne1 or h.nom).upper(), 1560 - gauche, 96, texte)
    _texte(dessin, (gauche, 320), h.ligne2 or h.slogan or hashtag(h.nom), 1560 - gauche, 48,
           texte if h.variante == "couleur" else accent, gras=False)  # fmt: skip
    return fond


def _titre_video(h: Habillage) -> Image.Image:
    """Vidéo horizontale : le titre du sujet en haut à gauche, comme un chapitre."""
    fond = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    dessin = ImageDraw.Draw(fond)
    bloc, texte, accent = _teintes(h)
    ligne1 = (h.ligne1 or "Le test").upper()
    ligne2 = h.ligne2 or h.nom
    police1 = _ajustee(ligne1, 1100, 84)
    police2 = _ajustee(ligne2, 1100, 36, gras=False)
    largeur = int(max(police1.getlength(ligne1), police2.getlength(ligne2))) + 110
    dessin.rectangle((96, 90, 96 + largeur, 270), fill=bloc)
    dessin.rectangle((96, 90, 110, 270), fill=accent if h.variante != "couleur" else BLANC)
    dessin.text((150, 112), ligne1, font=police1, fill=texte)
    dessin.text((150, 214), ligne2, font=police2, fill=texte)
    return fond


def _sticker_message(h: Habillage) -> Image.Image:
    """Un autocollant allongé : une phrase courte, pour WhatsApp ou une story."""
    fond = Image.new("RGBA", (1024, 400), (0, 0, 0, 0))
    dessin = ImageDraw.Draw(fond)
    bloc, texte, _ = _teintes(h)
    dessin.rounded_rectangle((12, 60, 1012, 340), radius=140, fill=BLANC)
    dessin.rounded_rectangle((30, 78, 994, 322), radius=122, fill=bloc)
    _pastille(fond, replace(h, variante="clair" if h.variante != "clair" else "couleur"),
              (150, 200), 82)  # fmt: skip
    _texte(dessin, (260, 150), (h.ligne1 or "Je passe le relais").upper(), 700, 64, texte)
    _texte(dessin, (260, 232), h.ligne2 or hashtag(h.nom), 700, 40, texte, gras=False)
    return fond


PHOTOS, VIDEOS, PUBLICATIONS, AUTOCOLLANTS = (
    "Cadres pour les photos", "Habillage des vidéos", "Publications prêtes à partager",
    "Autocollants et badges",
)  # fmt: skip
MODELES: dict[str, Modele] = {
    m.code: m
    for m in (
        Modele("cadre-story", "Cadre story, Reels, TikTok", "Photo ou vidéo verticale",
               (1080, 1920), "Mot-dièse", "Phrase", _cadre_story, PHOTOS),
        Modele("cadre-coin", "Cadre story à écharpe", "Le mot-dièse en travers du coin",
               (1080, 1920), "Mot-dièse", "Phrase du bas", _coin_story, PHOTOS),
        Modele("filtre-snapchat", "Filtre Snapchat", "Superposition plein écran",
               (1080, 2340), "Mot-dièse", "Phrase", _filtre_snapchat, PHOTOS),
        Modele("cadre-carre", "Cadre de publication carrée", "Photo pour Facebook, Instagram",
               (1080, 1080), "Titre", "Slogan", _cadre_carre, PHOTOS),
        Modele("cadre-paysage", "Cadre de photo horizontale", "Photo de groupe, d'activité",
               (1920, 1080), "Titre", "Mot-dièse", _cadre_paysage, PHOTOS),
        Modele("cadre-profil", "Cadre de photo de profil", "Anneau autour de votre photo",
               (1080, 1080), "Message", "Mot-dièse", _cadre_profil, PHOTOS),
        Modele("carton-ouverture", "Carton d'ouverture", "La première image d'une vidéo",
               (1080, 1920), "Accroche", "Sous-titre", _carton_ouverture, VIDEOS),
        Modele("bandeau-story", "Bandeau de vidéo verticale", "Le rôle et le thème de qui parle",
               (1080, 1920), "Rôle", "Thème", _bandeau_story, VIDEOS),
        Modele("bandeau-video", "Bandeau de vidéo horizontale", "Nommer qui parle à l'écran",
               (1920, 1080), "Prénom et nom", "Rôle ou thème", _bandeau_video, VIDEOS),
        Modele("titre-video", "Titre de chapitre (vidéo horizontale)", "Annoncer le sujet",
               (1920, 1080), "Sujet", "Sous-titre", _titre_video, VIDEOS),
        Modele("carton-fin", "Carton de fin de vidéo", "La dernière image d'une vidéo",
               (1080, 1920), "Slogan", "Mot-dièse", _carton_fin, VIDEOS),
        Modele("publication-message", "Message en grand", "Publication Instagram, Facebook",
               (1080, 1350), "Message", "Mot-dièse", _publication_message, PUBLICATIONS),
        Modele("publication-chiffre", "Chiffre clé", "Une date ou un chiffre et son sens",
               (1080, 1080), "Chiffre ou date", "Ce qu'il veut dire", _publication_chiffre,
               PUBLICATIONS),
        Modele("banniere", "Couverture de page Facebook", "Page ou groupe de la campagne",
               (1640, 624), "Titre", "Sous-titre", _banniere, PUBLICATIONS),
        Modele("badge", "Badge rond", "Autocollant WhatsApp, photo de profil",
               (1024, 1024), "Message", "Mot-dièse", _badge, AUTOCOLLANTS),
        Modele("sticker-message", "Autocollant message", "Une phrase courte à coller",
               (1024, 400), "Phrase", "Mot-dièse", _sticker_message, AUTOCOLLANTS),
    )
}  # fmt: skip
VARIANTES = {
    "couleur": "À la couleur de la campagne",
    "sombre": "Sur fond sombre",
    "clair": "Sur fond clair",
}


def propre(texte: str) -> str:
    """Une ligne de texte : sans retour à la ligne ni caractère de contrôle, et courte."""
    return " ".join("".join(c if c.isprintable() else " " for c in texte).split())[:LIGNE_MAX]


def png(code: str, h: Habillage) -> bytes:
    image = MODELES[code].dessiner(h)
    sortie = BytesIO()
    image.save(sortie, format="PNG", compress_level=6)
    return sortie.getvalue()


LISEZ_MOI = """KIT DE LA CAMPAGNE « {nom} »

Des images PNG à poser par-dessus vos photos et vos vidéos, aux couleurs de la campagne.
La partie transparente laisse voir votre photo ou votre vidéo.

COMMENT FAIRE
- CapCut : ajoutez votre vidéo, puis « Superposition » > « Ajouter une superposition » et
  choisissez l'image du kit. Étirez-la sur tout l'écran.
- TikTok, Reels, WhatsApp : dans l'éditeur, ajoutez l'image comme autocollant ou superposition.
- Le carton de fin se place après votre vidéo, 3 à 4 secondes.

FORMATS
- cadre-story, bandeau-story, carton-fin : 1080 × 1920 (vertical).
- cadre-carre : 1080 × 1080. bandeau-video : 1920 × 1080 (horizontal). badge : 1024 × 1024.

Pour changer les textes (votre prénom, votre rôle, le thème), ouvrez « Kit de la campagne »
sur le site : chaque modèle s'adapte avant d'être téléchargé.
Mot-dièse de la campagne : {hashtag}
"""


def archive(h: Habillage) -> bytes:
    """Tous les modèles, avec leurs textes par défaut, dans les trois variantes, et le mode
    d'emploi."""
    sortie = BytesIO()
    with zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED) as zip_:
        zip_.writestr("LISEZ-MOI.txt", LISEZ_MOI.format(nom=h.nom, hashtag=hashtag(h.nom)))
        for code in MODELES:
            for variante in VARIANTES:
                zip_.writestr(
                    f"{code}/{code}_{variante}.png",
                    png(code, replace(h, variante=variante)),
                )
    return sortie.getvalue()
