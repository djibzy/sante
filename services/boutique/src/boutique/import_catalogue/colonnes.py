"""Colonnes du fichier Excel des articles : une ligne par article et par couleur."""

import re
import unicodedata
from dataclasses import dataclass

FEUILLE = "Articles"
LIGNES_MODELE = 300  # lignes mises en forme dans le modèle
LIGNES_MAX = 1000  # lignes remplies lues dans un fichier

VENDU_TEL_QUEL = "Vendu tel quel"
OUI_NON = ("oui", "non")
CATEGORIES = {"libre": "Vente libre", "pharmaceutique": "Pharmaceutique"}


@dataclass(frozen=True)
class Colonne:
    cle: str
    titre: str
    aide: str
    largeur: int = 16
    obligatoire: bool = False
    longueur: int | None = None  # nombre de caractères au plus
    autres_titres: tuple[str, ...] = ()


COLONNES = (
    Colonne(
        "nom",
        "Nom",
        "Le nom de l'article. Pour une autre couleur du même article, remettez exactement le même "
        "nom sur la ligne suivante.",
        30,
        True,
        200,
        ("article", "produit", "nom de l'article"),
    ),
    Colonne("rayon", "Rayon", "Choisissez dans la liste.", 24, True),
    Colonne(
        "prix",
        "Prix",
        "Prix de vente en FCFA, sans virgule. Sur la ligne d'une autre couleur ou d'une grande "
        "taille, un prix différent ne vaut que pour cette ligne.",
        12,
        True,
        autres_titres=("prix public", "prix de vente"),
    ),
    Colonne(
        "couleur",
        "Couleur",
        "Une seule couleur par ligne, par exemple Bleu roi. Pour une teinte précise, ajoutez son "
        "code : Bleu roi #1f4fa8.",
        16,
        longueur=40,
    ),
    Colonne("tailles", "Tailles", "Séparées par des virgules : S, M, L. Ou : 36 à 45.", 18),
    Colonne(
        "stock",
        "Stock",
        "Pièces que vous avez. Avec plusieurs tailles, autant de nombres que de tailles, dans le "
        "même ordre : 5, 10, 8. Vide : le stock n'est pas suivi.",
        14,
        autres_titres=("quantite", "quantites"),
    ),
    Colonne(
        "photos",
        "Photos",
        "Collez la photo sur la ligne de l'article. Ou écrivez le nom du fichier de la photo "
        "(blouse.jpg), ou un lien https://. Plusieurs : séparez par des virgules.",
        26,
        autres_titres=("photo", "image", "images"),
    ),
    Colonne("resume", "Résumé", "Une phrase, sous le nom de l'article.", 34, longueur=300),
    Colonne("description", "Description", "Le texte de la fiche.", 40, longueur=5000),
    Colonne(
        "fabrication",
        "Fabrication",
        "Vendu tel quel, ou le poste de l'atelier qui fabrique l'article.",
        18,
    ),
    Colonne("personnalisable", "Personnalisable", "oui si on peut broder un nom dessus.", 15),
    Colonne("genre", "Genre", "Femme, Homme ou Mixte.", 10),
    Colonne("manches", "Manches", "Courtes ou Longues.", 10),
    Colonne("metiers", "Métiers", "Séparés par des virgules : Infirmier, Médecin.", 24),
    Colonne("collection", "Collection", "Par exemple Essentielle.", 16, longueur=60),
    Colonne("matiere", "Matière", "Par exemple Polycoton 210 g.", 22, longueur=200),
    Colonne("entretien", "Entretien", "Par exemple Lavage à 60 °C.", 22, longueur=300),
    Colonne("delai", "Délai (jours)", "Jours avant la remise de l'article. Vide : 7.", 12),
    Colonne("prix_pro", "Prix professionnel", "Pour les soignants vérifiés, en FCFA.", 16),
    Colonne(
        "cout",
        "Coût",
        "Ce que la pièce vous coûte, en FCFA, pour calculer votre marge. Les clients ne le voient "
        "jamais.",
        12,
        autres_titres=("cout de la piece", "prix de revient", "prix d'achat"),
    ),
    Colonne("prix_barre", "Prix barré", "L'ancien prix, plus haut, pendant une promotion.", 12),
    Colonne("nouveaute", "Nouveauté", "oui pour l'afficher dans les nouveautés.", 12),
    Colonne("en_ligne", "En ligne", "non pour préparer l'article sans le montrer. Vide : oui.", 10),
    Colonne(
        "categorie",
        "Catégorie",
        "Pharmaceutique : l'article passe par le pharmacien partenaire, sans prix. "
        "Vide : Vente libre.",
        16,
    ),
)
PAR_CLE = {c.cle: c for c in COLONNES}

METIERS_COURTS = {
    "infirmier": "Infirmier",
    "sage-femme": "Sage-femme",
    "medecin": "Médecin",
    "pharmacie": "Pharmacie",
    "laboratoire": "Laboratoire",
    "dentiste": "Dentiste",
    "aide-soignant": "Aide-soignant",
    "etudiant": "Étudiant",
}

# Pastilles des couleurs courantes ; une autre couleur s'écrit avec son code (#rrggbb).
COULEURS = {
    "Blanc": "#ffffff",
    "Écru": "#f2ead8",
    "Beige": "#d9c3a0",
    "Marron": "#6b4226",
    "Chocolat": "#4a2c1d",
    "Noir": "#1d1d1f",
    "Gris": "#8a8f96",
    "Gris clair": "#c9ccd1",
    "Gris chiné": "#9a9ea6",
    "Gris ardoise": "#5b6770",
    "Bleu": "#2563c9",
    "Bleu ciel": "#9fc9ea",
    "Bleu roi": "#1f4fa8",
    "Bleu marine": "#1c2a4a",
    "Bleu nuit": "#151f3d",
    "Bleu pétrole": "#1f5f70",
    "Turquoise": "#1aa6a6",
    "Vert": "#2f8f4e",
    "Vert bloc": "#2e8b6e",
    "Vert d'eau": "#9fd8c8",
    "Vert bouteille": "#1f4d3a",
    "Vert olive": "#6b7039",
    "Rose": "#e58fa5",
    "Rose poudré": "#e8b4b8",
    "Fuchsia": "#c9287c",
    "Rouge": "#c62828",
    "Bordeaux": "#7a1f35",
    "Orange": "#e07b1f",
    "Jaune": "#f2c230",
    "Moutarde": "#c9962b",
    "Doré": "#c5a04a",
    "Violet": "#6f3fa0",
    "Lilas": "#b9a3d6",
    "Prune": "#6b2d5c",
    "Wax bleu": "#2b5fb3",
    "Wax orange": "#e07b1f",
}


def normaliser(texte: str) -> str:
    """Pour comparer sans se soucier des majuscules, des accents ni des espaces."""
    sans_accents = "".join(
        c for c in unicodedata.normalize("NFKD", texte) if not unicodedata.combining(c)
    )
    return " ".join(sans_accents.replace("\u2019", "'").casefold().split())


def slug(texte: str, longueur: int = 120) -> str:
    return re.sub(r"[^a-z0-9]+", "-", normaliser(texte))[:longueur].strip("-")


def _titre(texte: str) -> str:
    return normaliser(re.sub(r"\(.*?\)|\*", " ", texte))


_TITRES = {_titre(t): c.cle for c in COLONNES for t in (c.titre, *c.autres_titres)}


def cle_du_titre(texte: str) -> str | None:
    return _TITRES.get(_titre(texte))
