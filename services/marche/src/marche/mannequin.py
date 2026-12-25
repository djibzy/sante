"""Les vêtements de Bibou qui n'ont pas de photo : portés par son mannequin, dans leur couleur.

Mêmes images et même règle que l'interface de Bibou (web/boutique/app/components/Mannequin.vue) :
chaque vêtement est une photo blanche, multipliée par sa couleur. Copie des images nécessaires dans
``mannequin_images`` : le marché ne lit pas les fichiers d'un autre produit."""

import re
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops

IMAGES = Path(__file__).parent / "mannequin_images"
HEXA = re.compile(r"^[0-9a-f]{6}$")
COTE = 600
# Les vêtements à poser, du dessous au dessus, et le carré montré (gauche, haut, côté) sur une
# photo de 600 × 1200.
BUSTE, JAMBES, PIEDS, TETE = (118, 108, 364), (0, 480, 600), (170, 927, 261), (189, 0, 222)
FORMES: dict[str, tuple[tuple[str, ...], tuple[int, int, int]]] = {
    "tunique": (("tunique",), BUSTE),
    "polo": (("polo",), BUSTE),
    "blouse": (("blouse",), (60, 120, 480)),
    "gilet": (("gilet",), BUSTE),
    "tenue-de-bloc": (("pantalon", "tunique"), (0, 160, 600)),
    "pantalon": (("pantalon",), JAMBES),
    "pantalon-cargo": (("pantalon-cargo",), JAMBES),
    "basket": (("basket",), PIEDS),
    "sabot": (("sabot",), PIEDS),
    "calot": (("calot",), TETE),
}


def forme_de(rayon: str, slug: str) -> str | None:
    """Comme « formeArticle » dans Bibou ; None : ce n'est pas un vêtement photographié."""
    if rayon == "pantalons":
        return "pantalon-cargo" if "cargo" in slug else "pantalon"
    if rayon == "tenues-de-bloc":
        return "calot" if "calot" in slug else "tenue-de-bloc"
    if rayon == "chaussures":
        return "sabot" if "sabot" in slug else "basket"
    if rayon == "gilets-polos":
        return "polo" if "polo" in slug else "gilet"
    return {"blouses-medicales": "blouse", "tuniques": "tunique"}.get(rayon)


def adresse(rayon: str, slug: str, genre: str | None, couleur: str | None) -> str:
    """L'adresse de l'image d'un article ; vide si le mannequin ne peut pas le porter."""
    forme = forme_de(rayon, slug)
    teinte = (couleur or "").lower().removeprefix("#")
    if forme is None or not HEXA.match(teinte):
        return ""
    sexe = "homme" if genre == "homme" else "femme"
    return f"/api/v1/mannequin/{sexe}-{forme}-{teinte}.webp"


@lru_cache(maxsize=256)
def composer(genre: str, forme: str, teinte: str) -> bytes | None:
    if genre not in ("femme", "homme") or forme not in FORMES or not HEXA.match(teinte):
        return None
    vetements, (gauche, haut, cote) = FORMES[forme]
    r, g, b = (int(teinte[i : i + 2], 16) for i in (0, 2, 4))
    if max(r, g, b) < 40:  # un noir pur efface les plis
        r, g, b = (round(c + (255 - c) * 0.1) for c in (r, g, b))

    def lire(nom: str) -> Image.Image:
        with Image.open(IMAGES / genre / f"{nom}.webp") as fichier:
            return fichier.convert("RGBA")

    corps = lire("base")
    # Autour du vêtement, le corps et le mur retouchés passent sous tous les vêtements.
    for nom in reversed(vetements):
        corps.alpha_composite(lire(f"{nom}-fond").resize(corps.size))
    for nom in vetements:
        blanc = lire(nom).resize(corps.size)
        teint = ImageChops.multiply(
            blanc.convert("RGB"), Image.new("RGB", corps.size, (r, g, b))
        ).convert("RGBA")
        teint.putalpha(blanc.getchannel("A"))
        corps.alpha_composite(teint)
    image = corps.convert("RGB").crop((gauche, haut, gauche + cote, haut + cote))
    sortie = BytesIO()
    image.resize((COTE, COTE), Image.Resampling.LANCZOS).save(sortie, "WEBP", quality=82)
    return sortie.getvalue()
