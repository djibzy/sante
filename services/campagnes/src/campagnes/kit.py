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


# --- Outils de dessin -----------------------------------------------------------------------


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


def _ouvrir(image: bytes | None) -> Image.Image | None:
    """Le logo sans ses marges transparentes ; rien s'il ne se lit pas."""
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


MODELES: dict[str, Modele] = {
    m.code: m
    for m in (
        Modele("cadre-story", "Cadre story, Reels, TikTok", "Photo ou vidéo verticale",
               (1080, 1920), "Mot-dièse", "Phrase", _cadre_story),
        Modele("cadre-carre", "Cadre de publication carrée", "Photo pour Facebook, Instagram",
               (1080, 1080), "Titre", "Slogan", _cadre_carre),
        Modele("bandeau-video", "Bandeau de vidéo horizontale", "Nommer qui parle à l'écran",
               (1920, 1080), "Prénom et nom", "Rôle ou thème", _bandeau_video),
        Modele("bandeau-story", "Bandeau de vidéo verticale", "Le rôle et le thème de qui parle",
               (1080, 1920), "Rôle", "Thème", _bandeau_story),
        Modele("carton-fin", "Carton de fin de vidéo", "La dernière image d'une vidéo",
               (1080, 1920), "Slogan", "Mot-dièse", _carton_fin),
        Modele("badge", "Badge rond", "Autocollant WhatsApp, photo de profil",
               (1024, 1024), "Message", "Mot-dièse", _badge),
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
    image.save(sortie, format="PNG", optimize=True)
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
