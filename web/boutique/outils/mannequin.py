"""Découpe les vêtements du mannequin photographié (public/mannequin).

Le mannequin est une photo générée par IA (Canva), une femme et un homme, en vêtements noirs.
Chaque vêtement est une autre version de la même photo, avec le vêtement en blanc. Ce script met
les deux photos en regard et écrit, pour chaque vêtement, deux images de même cadre :

- `<vetement>.webp` : le vêtement blanc seul, avec ses plis, sur fond transparent ; l'interface
  le teint dans la couleur choisie ;
- `<vetement>-fond.webp` : ce qui réapparaît autour (peau, mur) là où le vêtement noir de la
  photo de base dépassait ; vide s'il n'y en a pas.

Usage : uv run --with pillow --with numpy --with scipy python web/boutique/outils/mannequin.py \
    <dossier des photos> web/boutique/public/mannequin

Le dossier contient <femme|homme>-<base|tunique|pantalon|blouse|polo|gilet>.png. La photo
« tunique » porte aussi le calot et les baskets, « pantalon » les sabots, « polo » le pantalon
cargo. Les photos <genre>-dos-<base|tunique|polo|blouse|gilet>.png donnent la vue de dos, pour un
logo brodé dans le dos.
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

LARGEUR, HAUTEUR = 600, 1200
VUES = ("femme", "homme", "femme-dos", "homme-dos")
# Vêtement : (photo source, bande de l'image en parts de la hauteur, morceaux gardés).
VETEMENTS = {
    "tunique": ("tunique", (0.16, 0.52), 1),
    "calot": ("tunique", (0.02, 0.125), 1),
    "basket": ("tunique", (0.855, 0.97), 2),
    "pantalon": ("pantalon", (0.36, 0.9), 1),
    "sabot": ("pantalon", (0.885, 0.97), 2),
    "blouse": ("blouse", (0.16, 0.7), 2),
    "polo": ("polo", (0.16, 0.489), 1),
    "pantalon-cargo": ("polo", (0.485, 0.9), 1),
    "gilet": ("gilet", (0.15, 0.53), 2),
}
VETEMENTS_DOS = {
    "tunique": ("tunique", (0.15, 0.53), 1),
    "polo": ("polo", (0.14, 0.52), 1),
    "blouse": ("blouse", (0.14, 0.7), 1),
    "gilet": ("gilet", (0.13, 0.53), 1),
}
# Ourlet du polo et haut du sabot de la femme, un peu plus haut que ceux de l'homme.
BANDES = {
    ("femme", "polo"): (0.16, 0.4765),
    ("femme", "pantalon-cargo"): (0.476, 0.9),
}
OUVERTS = {"blouse", "gilet"}  # portés ouverts : le milieu montre ce qu'on porte dessous


def ouvrir(chemin: Path) -> np.ndarray:
    image = Image.open(chemin).convert("RGB")
    return np.asarray(image.resize((LARGEUR, HAUTEUR), Image.Resampling.LANCZOS)).astype(np.float32)


def blanc(photo: np.ndarray, base: np.ndarray, de_dos: bool) -> np.ndarray:
    """Pixels du vêtement : clairs, sans teinte, et différents de la photo de base."""
    clair = photo.min(axis=2)
    teinte = photo.max(axis=2) - clair
    ecart = np.abs(photo - base).max(axis=2)
    # Sur le vêtement noir ou la peau, un pli à l'ombre reste loin de la photo de base.
    # Une manche blanche devant le mur clair s'en écarte peu, mais elle n'a pas sa teinte chaude.
    franc = (ecart > 60) | ((ecart > 15) & (clair > 212))
    devant_le_mur = (ecart > 8) & (clair > 208) & (teinte < 8)
    # Le mur là où la photo de base avait une manche noire : très différent, mais ce n'est pas elle.
    # Seulement de dos : de face, l'ombre d'un gilet ouvert a la même teinte.
    mur = de_dos & (photo[..., 0] - photo[..., 2] >= 8) & (clair > 185) & (clair < 213)
    return (clair > 132) & (teinte < 15) & (franc | devant_le_mur) & ~mur


def morceaux(masque: np.ndarray, nombre: int) -> np.ndarray:
    etiquettes, total = ndimage.label(masque)
    if total == 0:
        return masque
    tailles = ndimage.sum_labels(masque, etiquettes, np.arange(1, total + 1))
    gardes = np.argsort(tailles)[::-1][:nombre] + 1
    return np.isin(etiquettes, gardes)


def lisser(masque: np.ndarray, rayon: float) -> np.ndarray:
    """Contour régulier : les dents laissées par la compression de la photo disparaissent."""
    return ndimage.gaussian_filter(masque.astype(np.float32), rayon) > 0.5


def decouper(
    photo: np.ndarray,
    base: np.ndarray,
    bande: tuple[float, float],
    nombre: int,
    ouvert: bool,
    de_dos: bool,
) -> tuple[np.ndarray, np.ndarray]:
    haut, bas = int(bande[0] * HAUTEUR), int(bande[1] * HAUTEUR)
    zone = np.zeros((HAUTEUR, LARGEUR), bool)
    zone[haut:bas] = True
    if ouvert:  # sous les poignets : la main et le mur, jamais la blouse
        zone[int(0.511 * HAUTEUR) :, : int(0.265 * LARGEUR)] = False
        zone[int(0.511 * HAUTEUR) :, int(0.735 * LARGEUR) :] = False
    masque = ndimage.binary_opening(blanc(photo, base, de_dos) & zone, iterations=2)
    masque = morceaux(masque, nombre)
    masque = ndimage.binary_closing(masque, iterations=5) & zone
    trous = ndimage.binary_fill_holes(masque) & ~masque
    etiquettes, total = ndimage.label(trous)
    for i in range(1, total + 1):  # ombres et plis, pas l'ouverture d'une encolure
        if (etiquettes == i).sum() < 900:
            masque |= etiquettes == i
    masque = morceaux(lisser(masque, 3.2), nombre) & zone
    # Bord adouci, couleur du tissu étendue sous le bord.
    dedans = ndimage.binary_erosion(masque, iterations=3)
    alpha = np.clip(ndimage.gaussian_filter(masque.astype(np.float32), 1.3) * 1.5 - 0.2, 0, 1)
    _, (ly, lx) = ndimage.distance_transform_edt(~dedans, return_indices=True)
    # Les plis en gris, un peu renforcés : la photo d'un tissu blanc est surexposée, et un tissu
    # de couleur marque davantage ses plis.
    gris = photo[ly, lx].mean(axis=2)
    niveau = np.percentile(gris[dedans], 75)
    gris = np.clip(gris / niveau, 0, 1.03) ** 2.1
    flou = ndimage.gaussian_filter(gris, 9)
    gris = np.clip(gris + 0.6 * (gris - flou), 0, 1) * 255
    vetement = np.dstack([gris, gris, gris, alpha * 255]).round().astype(np.uint8)

    # Vêtement noir de la photo de base qui dépasserait autour : on y remet la peau ou le mur de
    # la photo source, pris un peu à l'écart du vêtement pour ne pas laisser de liseré blanc.
    reste_blanc = (photo.min(axis=2) > 222) & (np.ptp(photo, axis=2) < 15)
    pourtour = ndimage.binary_dilation(masque, iterations=4) | (
        reste_blanc & ndimage.binary_dilation(masque, iterations=16)
    )
    _, (ly, lx) = ndimage.distance_transform_edt(pourtour, return_indices=True)
    entourage = photo[ly, lx]
    autour = ndimage.binary_dilation(masque, iterations=26) & zone
    tissu_noir = (base.max(axis=2) < 72) & (np.ptp(base, axis=2) < 16)  # pas l'ombre d'une main
    noir = tissu_noir & (entourage.max(axis=2) > 90) & autour
    if ouvert:
        noir[int(0.5 * HAUTEUR) :] = False
        noir[:, int(0.36 * LARGEUR) : int(0.64 * LARGEUR)] = False
    noir = ndimage.binary_opening(noir, iterations=1)
    noir = ndimage.binary_dilation(noir, iterations=3) & autour
    voile = np.clip(ndimage.gaussian_filter(noir.astype(np.float32), 1.0) * 1.4 - 0.1, 0, 1)
    fond = np.dstack([entourage, voile * 255]).round().astype(np.uint8)
    return vetement, fond


def enregistrer(pixels: np.ndarray, chemin: Path, qualite: int) -> None:
    Image.fromarray(pixels, "RGBA").save(chemin, quality=qualite, method=6)


def une_vue(source: Path, cible: Path, vue: str) -> None:
    dossier = cible / vue
    dossier.mkdir(parents=True, exist_ok=True)
    base = ouvrir(source / f"{vue}-base.png")
    Image.fromarray(base.clip(0, 255).astype(np.uint8)).save(
        dossier / "base.webp", quality=88, method=6
    )
    de_dos = vue.endswith("-dos")
    vetements = VETEMENTS_DOS if de_dos else VETEMENTS
    for nom, (photo, bande, nombre) in vetements.items():
        bande = BANDES.get((vue, nom), bande)
        source_photo = ouvrir(source / f"{vue}-{photo}.png")
        vetement, fond = decouper(source_photo, base, bande, nombre, nom in OUVERTS, de_dos)
        enregistrer(vetement, dossier / f"{nom}.webp", 86)
        enregistrer(fond, dossier / f"{nom}-fond.webp", 84)
        print(vue, nom)


def principal(source: Path, cible: Path) -> None:
    with ProcessPoolExecutor() as executeur:
        for travail in [executeur.submit(une_vue, source, cible, vue) for vue in VUES]:
            travail.result()


if __name__ == "__main__":
    principal(Path(sys.argv[1]), Path(sys.argv[2]))
