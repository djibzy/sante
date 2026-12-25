"""Texte brodé à la demande : ce qui tient sur une tenue, la couleur du fil et l'écriture.

Le texte est gardé tel que le client l'écrit, sur une ligne « Nom, fonction » : la première
virgule sépare les deux lignes brodées. Chacune tient en ``SIGNES_PAR_LIGNE`` signes, la largeur
d'une poitrine. Sans fil ni écriture choisis, l'atelier décide (le fil le plus lisible sur le
tissu, l'écriture classique).
"""

from enum import StrEnum

SIGNES_PAR_LIGNE = 30
POSTE = "broderie"
TROP_LONG = (
    f"le texte brodé dépasse {SIGNES_PAR_LIGNE} signes par ligne : raccourcissez le nom ou la "
    "fonction"
)


class Fil(StrEnum):
    BLANC = "blanc"
    NOIR = "noir"
    MARINE = "marine"
    BLEU = "bleu"
    VERT = "vert"
    BORDEAUX = "bordeaux"
    ROSE = "rose"
    DORE = "dore"


class Ecriture(StrEnum):
    CLASSIQUE = "classique"
    BATON = "baton"
    CURSIVE = "cursive"


FILS: dict[Fil, str] = {
    Fil.BLANC: "blanc",
    Fil.NOIR: "noir",
    Fil.MARINE: "bleu marine",
    Fil.BLEU: "bleu roi",
    Fil.VERT: "vert",
    Fil.BORDEAUX: "bordeaux",
    Fil.ROSE: "rose",
    Fil.DORE: "doré",
}
ECRITURES: dict[Ecriture, str] = {
    Ecriture.CLASSIQUE: "classique",
    Ecriture.BATON: "bâton",
    Ecriture.CURSIVE: "cursive",
}


def lignes(texte: str | None) -> tuple[str, str]:
    """« Dr Traoré, Cardiologue » : le nom, puis la fonction (vide sans virgule)."""
    nom, _, fonction = (texte or "").partition(",")
    return nom.strip(), fonction.strip()


def trop_long(texte: str | None) -> bool:
    return any(len(ligne) > SIGNES_PAR_LIGNE for ligne in lignes(texte))


def finition(fil: str | None, ecriture: str | None) -> str | None:
    """« fil doré, écriture cursive » ; rien quand l'atelier décide."""
    morceaux = []
    if fil:
        morceaux.append(f"fil {FILS.get(Fil(fil), fil)}")
    if ecriture:
        morceaux.append(f"écriture {ECRITURES.get(Ecriture(ecriture), ecriture)}")
    return ", ".join(morceaux) or None
