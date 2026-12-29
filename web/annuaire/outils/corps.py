"""Décline les corps du guide des symptômes selon la corpulence (public/corps).

Une seule photo par vue (femme, homme, de face, de dos, générées par IA pour Bibou : aucune personne
réelle). Le script l'élargit ou l'amincit, ligne par ligne : ventre, hanches, bras, jambes, visage. Les
quatre photos ont la même pose, donc les mêmes repères. La même déformation est écrite dans
app/utils/corps-formes.ts : les zones à toucher suivent chaque corps, sans être redessinées.

Usage : uv run --with pillow --with numpy --with scipy python web/annuaire/outils/corps.py \
    web/boutique/public/mannequin web/annuaire
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.interpolate import PchipInterpolator

LARGEUR, HAUTEUR = 600, 1200
MILIEU = LARGEUR / 2
PAS = 20  # maille, en pixels, de la déformation donnée à l'interface

# Repères à droite du milieu, en pixels : bord du corps, puis bras (dedans, dehors), à chaque hauteur.
BORD = {0: 50, 160: 46, 205: 36, 225: 48, 250: 92, 310: 92, 360: 90, 410: 88, 460: 90, 510: 97,
        560: 106, 610: 114, 710: 110, 810: 107, 910: 115, 960: 113, 1060: 104, 1110: 128, 1199: 140}  # fmt: skip
BRAS_DEDANS = {0: 60, 205: 46, 250: 96, 360: 94, 410: 98, 460: 104, 510: 111, 560: 130, 610: 142,
               660: 130, 720: 130, 1199: 160}  # fmt: skip
BRAS_DEHORS = {0: 80, 205: 62, 235: 110, 260: 126, 310: 144, 360: 148, 410: 150, 460: 161, 510: 168,
               560: 172, 610: 177, 660: 190, 720: 192, 1199: 200}  # fmt: skip
ENTREJAMBE = {0: 0, 640: 0, 660: 4, 710: 13, 760: 22, 810: 31, 860: 42, 910: 46, 1010: 52, 1199: 60}

# Largeur du corps par rapport à la photo, à chaque hauteur.
OBESE = {0: 1.02, 90: 1.04, 165: 1.16, 205: 1.32, 250: 1.17, 320: 1.3, 400: 1.46, 480: 1.6, 560: 1.54,
         660: 1.42, 760: 1.3, 840: 1.2, 910: 1.22, 1010: 1.12, 1065: 1.0, 1199: 1.0}  # fmt: skip
MAIGRE = {0: 1.0, 90: 0.97, 165: 0.88, 205: 0.8, 250: 0.92, 320: 0.84, 400: 0.77, 480: 0.76, 560: 0.8,
          660: 0.76, 760: 0.73, 840: 0.82, 910: 0.76, 1010: 0.82, 1070: 0.88, 1125: 1.0, 1199: 1.0}  # fmt: skip
# Corpulence : (profil, part du profil, épaisseur des bras, décalage des bras à l'épaule et à la main).
CORPULENCES = {
    "tres-maigre": (MAIGRE, 1.0, 0.68, -7, -8),
    "mince": (MAIGRE, 0.45, 0.86, -3, -4),
    "forte": (OBESE, 0.5, 1.2, 9, 32),
    "obese": (OBESE, 1.0, 1.4, 17, 60),
}


def courbe(points: dict[int, float]) -> np.ndarray:
    return PchipInterpolator(list(points), list(points.values()))(np.arange(HAUTEUR))


def deplacement(corpulence: str) -> np.ndarray:
    """De combien chaque point de la moitié droite s'écarte du milieu : [hauteur, distance]."""
    profil, part, epaisseur, epaule, main = CORPULENCES[corpulence]
    bord, dedans, dehors, entre = map(courbe, (BORD, BRAS_DEDANS, BRAS_DEHORS, ENTREJAMBE))
    large = 1 + (courbe(profil) - 1) * part
    hauteurs = np.arange(HAUTEUR)
    ecart_bord = bord * (large - 1)
    ecart_bras = np.interp(hauteurs, [205, 250, 420, 700], [0, epaule, (epaule + 2 * main) / 3, main])
    if part * (large.max() - 1) > 0.1:
        ecart_bras = np.maximum(ecart_bras, ecart_bord * (hauteurs < 720))
    ecart_main = 1 + (epaisseur - 1) * np.interp(hauteurs, [560, 640], [1, 0.25])
    ecart_dehors = ecart_bras + (dehors - dedans) * (ecart_main - 1)
    # Sous les mains, il n'y a plus que la jambe : le décor suit son bord, et les pieds ne bougent pas.
    sous_les_mains = np.interp(hauteurs, [715, 760], [0, 1])
    ecart_bras += (ecart_bord - ecart_bras) * sous_les_mains
    ecart_dehors += (ecart_bord - ecart_dehors) * sous_les_mains
    # Les cuisses se rapprochent quand elles grossissent, s'écartent quand elles maigrissent.
    ecart_entre = -entre * (large - 1) * 0.9
    distances = np.arange(int(MILIEU) + 1)
    champ = np.empty((HAUTEUR, len(distances)))
    for y in range(HAUTEUR):
        champ[y] = np.interp(
            distances,
            [0, entre[y] + 0.5, bord[y], max(dedans[y], bord[y] + 2), dehors[y] + 3, MILIEU],
            [0, ecart_entre[y], ecart_bord[y], ecart_bras[y], ecart_dehors[y], 0],
        )
    lisse = ndimage.gaussian_filter(champ, (9, 3), mode="nearest")
    # Le milieu ne bouge pas, et rien ne sort de l'image.
    return np.minimum(lisse * np.minimum(distances / 6, 1), MILIEU - distances)


def deformer(photo: np.ndarray, champ: np.ndarray) -> Image.Image:
    distances = np.arange(champ.shape[1])
    source = np.empty((HAUTEUR, LARGEUR))
    x = np.arange(LARGEUR) - MILIEU
    for y in range(HAUTEUR):
        arrivee = np.maximum.accumulate(distances + champ[y])
        source[y] = MILIEU + np.sign(x) * np.interp(np.abs(x), arrivee, distances)
    lignes = np.repeat(np.arange(HAUTEUR)[:, None], LARGEUR, 1)
    couches = [
        ndimage.map_coordinates(photo[..., c], [lignes, source], order=3, mode="nearest")
        for c in range(3)
    ]
    return Image.fromarray(np.clip(np.stack(couches, 2), 0, 255).astype(np.uint8))


def main(photos: Path, annuaire: Path) -> None:
    champs = {nom: deplacement(nom) for nom in CORPULENCES}
    for vue in ("femme", "femme-dos", "homme", "homme-dos"):
        photo = np.asarray(Image.open(photos / vue / "base.webp").convert("RGB")).astype(np.float32)
        for nom, champ in champs.items():
            deformer(photo, champ).save(
                annuaire / "public/corps" / f"{vue}-{nom}.webp", quality=82, method=6
            )
    grille = {nom: np.rint(c[::PAS, ::PAS]).astype(int).tolist() for nom, c in champs.items()}
    lignes = "\n".join(
        f"  '{nom}': {json.dumps(valeurs, separators=(',', ':'))}," for nom, valeurs in grille.items()
    )
    (annuaire / "app/utils/corps-formes.ts").write_text(
        "// Écrit par outils/corps.py, ne pas modifier à la main : de combien chaque point du corps\n"
        "// s'écarte du milieu selon la corpulence, tous les PAS_FORMES pixels (hauteur, puis distance).\n"
        f"export const PAS_FORMES = {PAS}\n"
        f"export const FORMES: Record<string, number[][]> = {{\n{lignes}\n}}\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
