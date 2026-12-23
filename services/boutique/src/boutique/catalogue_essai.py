"""Catalogue d'essai de Yasal Santé, vu par le seul propriétaire en mode aperçu.

Repris du catalogue 2026 d'un fabricant que le propriétaire a fourni pour tester la boutique
avant l'arrivée des vrais produits : mêmes coupes, tissus, tailles et couleurs, sous la marque
Yasal et avec des collections aux noms maliens. Les noms des modèles sont des prénoms maliens et
les textes sont réécrits. Les prix sont ceux du fabricant (hors taxes) convertis en FCFA et
arrondis à 500 : ce sont des prix d'essai, pas une grille de vente.

S'y ajoutent des idées cadeaux (page « Offrir »), proposées par la boutique et non par le
fabricant, à des prix d'essai estimés.

Tout produit chargé ici est un produit d'essai (``est_essai``) et reste inactif : le public ne
le voit jamais, personne ne peut le commander, rien ne part à l'atelier ni chez l'imprimeur.
``effacer`` les retire tous d'un coup.
"""

import unicodedata
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.donnees_demo import _produit, poste, variantes
from boutique.models import MouvementStock, Produit, Rayon

EURO = 655.957
PREFIXE = "essai-"
DELAI = 15
REMISE_EQUIPE = [{"a_partir_de": 10, "remise_pourcent": 10}]  # dès 10 articles, comme le fabricant


def fcfa(euros_ht: float) -> int:
    """Prix hors taxes du fabricant en FCFA, arrondi à 500."""
    return round(euros_ht * EURO / 500) * 500


# Couleurs (nom, teinte de la pastille)
BLANC = ("Blanc", "#ffffff")
NOIR = ("Noir", "#1d1d1f")
PECHE = ("Pêche", "#f4b9a0")
TILLEUL = ("Tilleul", "#c9d98a")
AZUR = ("Azur", "#3d8fd6")
BLEU_CLAIR = ("Bleu clair", "#a9cfee")
ROSE_PALE = ("Rose pâle", "#efc6cc")
BEIGE = ("Beige", "#d9c6a5")
OLIVE = ("Olive", "#707a3a")
SAUGE = ("Sauge", "#a3b49a")
ARDOISE = ("Ardoise", "#4c5660")
SABLE = ("Sable", "#d8c39b")
ABRICOT = ("Abricot", "#f0a35e")
FRAMBOISE = ("Framboise", "#c2255c")
CASSIS = ("Cassis", "#5b1f4f")
ANIS = ("Anis", "#b6d33b")
POMME = ("Pomme", "#5fb648")
KAKI = ("Kaki", "#6d6a3e")
FORET = ("Forêt", "#1f5a3a")
EMERAUDE = ("Émeraude", "#119a72")
MARINE = ("Marine", "#1c2a4a")
BLEU_ROI = ("Bleu roi", "#1f4fa8")
BLEU_CIEL = ("Bleu ciel", "#9fc9ea")
CANARD = ("Canard", "#13687a")
OCEAN = ("Océan", "#1f7fb0")
JEAN = ("Jean", "#3f5f8a")
JEAN_ABRICOT = ("Jean et abricot", "#3f5f8a")
JEAN_OCEAN = ("Jean et océan", "#3f5f8a")
GRIS = ("Gris", "#8d9196")
ROSE = ("Rose", "#e58fa5")
VERT_MOUSSE = ("Vert mousse", "#5d7a3a")
BLEU_PETROLE = ("Bleu pétrole", "#1d5363")

S_4XL = ("S", "M", "L", "XL", "XXL", "4XL")
S_XXL = ("S", "M", "L", "XL", "XXL")
M_XXL = ("M", "L", "XL", "XXL")
POINTURES = tuple(str(p) for p in range(36, 46))

TOUS = ["infirmier", "sage-femme", "medecin", "aide-soignant", "pharmacie", "laboratoire"]

JAVEL = "Tissu qui résiste à l'eau de Javel. Lavage à 60 °C, séchage rapide."

# Collections aux noms maliens
DJOLIBA = "Djoliba"  # tissu fluide « peau de pêche »
SAHEL = "Sahel"  # tissu doux à base de fibre de bois
BAMAKO = "Bamako"  # la collection de référence, coton et polyester
BOGOLAN = "Bogolan"  # version jean
SEGOU = "Ségou"  # tissu sport extensible

TISSU = {
    DJOLIBA: "Fluide et extensible : 67 % polyester, 27 % viscose, 6 % élasthanne",
    SAHEL: "Doux et respirant : 48 % Tencel, 48 % polyester, 4 % élasthanne",
    BAMAKO: "Solide et souple : 50 % coton, 50 % polyester",
    BOGOLAN: "Jean souple : 77 % coton, 23 % polyester",
    SEGOU: "Sport extensible : 92 % polyester, 8 % élasthanne",
}

COULEURS = {
    DJOLIBA: (BLANC, NOIR, PECHE, TILLEUL, AZUR, BLEU_CLAIR),
    SAHEL: (BLANC, NOIR, ROSE_PALE, BEIGE, OLIVE, SAUGE),
    BOGOLAN: (JEAN, JEAN_ABRICOT, JEAN_OCEAN),
    SEGOU: (GRIS, NOIR, ROSE, VERT_MOUSSE, MARINE, BLEU_PETROLE),
}


def _modele(
    prenom: str,
    type_: str,
    collection: str | None,
    rayon: str,
    resume: str,
    prix: int,
    **autres: Any,
) -> dict[str, Any]:
    slug = PREFIXE + _slug(f"{prenom} {collection}" if collection else type_)
    nom = f"{type_} {prenom}" + (f" · {collection}" if collection else "")
    couleurs = autres.pop("couleurs", COULEURS.get(collection or "", ()))
    vetement = rayon != "chaussures"
    return _produit(
        slug,
        nom,
        rayon,
        resume,
        prix,
        None,
        couleurs=couleurs,
        delai=DELAI,
        personnalisable=vetement,
        metiers=autres.pop("metiers", TOUS),
        collection=collection,
        matiere=TISSU.get(collection or "", autres.pop("matiere", "")),
        entretien=JAVEL if vetement else "",
        paliers=REMISE_EQUIPE,
        **autres,
    )


def _slug(texte: str) -> str:
    sans_accents = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return "-".join(sans_accents.lower().replace("'", " ").replace("·", " ").split())


def _objet(slug: str, nom: str, resume: str, prix: int, **autres: Any) -> dict[str, Any]:
    """Idée cadeau (page « Offrir »), sans taille à choisir. Ces articles ne viennent pas du
    fabricant : ce sont des propositions, à des prix d'essai ronds, à fixer avec les
    fournisseurs."""
    slug = PREFIXE + slug
    return _produit(
        slug, nom, "accessoires", resume, prix, None, delai=DELAI, metiers=TOUS, **autres
    )


BROD = " Brodé à votre nom ou au logo de votre structure."

PRODUITS: list[dict[str, Any]] = [
    # Djoliba : tissu fluide « peau de pêche »
    _modele(
        "Awa",
        "Blouse femme",
        DJOLIBA,
        "blouses-medicales",
        "Coupe cintrée, fermeture éclair invisible, grandes fentes sur les côtés.",
        fcfa(49.90),
        tailles=S_4XL,
        genre="femme",
        manches="courtes",
        est_nouveau=True,
        description="Deux poches plaquées devant, fermeture éclair cachée, longueur dos "
        "72 cm. Un tissu nouvelle génération, doux comme une peau de pêche." + BROD,
    ),
    _modele(
        "Bintou",
        "Tunique unisexe",
        DJOLIBA,
        "tuniques",
        "Coupe droite, col en V, une poche poitrine.",
        fcfa(49.90),
        tailles=M_XXL,
        genre="mixte",
        manches="courtes",
        est_nouveau=True,
        description="La tunique pour toute l'équipe : col en V, poche poitrine, longueur "
        "dos 70 cm." + BROD,
    ),
    _modele(
        "Moussa",
        "Blouse homme",
        DJOLIBA,
        "blouses-medicales",
        "Coupe droite et large, fermeture éclair discrète, trois poches.",
        fcfa(49.90),
        tailles=M_XXL,
        genre="homme",
        manches="courtes",
        est_nouveau=True,
        description="Deux poches plaquées devant et une poche cœur, longueur dos 78 cm." + BROD,
    ),
    _modele(
        "Kadi et Sidi",
        "Gilet sans manches",
        DJOLIBA,
        "gilets-polos",
        "Gilet droit ouvert, deux poches : spécial pharmacie.",
        fcfa(46.90),
        tailles=("S/M", "M/L", "L/XL"),
        genre="mixte",
        est_nouveau=True,
        metiers=["pharmacie", "laboratoire"],
        description="Gilet homme (Sidi) ou femme (Kadi), ouvert devant, longueur dos 74 cm." + BROD,
    ),
    _modele(
        "Mariam",
        "Pantalon femme",
        DJOLIBA,
        "pantalons",
        "Taille élastique avec cordon, cinq poches.",
        fcfa(46.90),
        tailles=S_XXL,
        genre="femme",
        est_nouveau=True,
        description="Deux poches devant, deux derrière et une sur le côté. Entrejambe 80 cm.",
    ),
    _modele(
        "Seydou",
        "Pantalon homme",
        DJOLIBA,
        "pantalons",
        "Taille élastique avec cordon, trois poches.",
        fcfa(46.90),
        tailles=M_XXL,
        genre="homme",
        est_nouveau=True,
        description="Deux poches devant et une sur le côté. Entrejambe 85 cm.",
    ),
    # Sahel : tissu doux à base de fibre de bois
    _modele(
        "Oumou",
        "Blouse femme",
        SAHEL,
        "blouses-medicales",
        "Coupe cintrée zippée, col dégagé, trois poches. La plus vendue.",
        fcfa(66.50),
        tailles=S_XXL,
        genre="femme",
        manches="courtes",
        description="Larges fentes sur les hanches, longueur dos 74 cm. Un tissu doux, "
        "respirant, qui garde la fraîcheur." + BROD,
    ),
    _modele(
        "Fanta",
        "Blouse femme à enfiler",
        SAHEL,
        "blouses-medicales",
        "Encolure en V au col et aux manches, trois poches.",
        fcfa(66.50),
        tailles=S_XXL,
        genre="femme",
        manches="courtes",
        description="Tunique cintrée à enfiler, fentes sur les hanches, longueur dos 70 cm." + BROD,
    ),
    _modele(
        "Nana",
        "Blouse kimono",
        SAHEL,
        "blouses-medicales",
        "Fermeture croisée avec un nœud : s'ajuste à toutes les silhouettes.",
        fcfa(66.50),
        tailles=S_XXL,
        genre="femme",
        manches="courtes",
        couleurs=(
            ("Blanc et beige", "#ffffff"),
            ("Noir et beige", "#1d1d1f"),
            ("Rose pâle et blanc", "#efc6cc"),
            ("Beige et blanc", "#d9c6a5"),
            ("Olive et sauge", "#707a3a"),
            ("Sauge et olive", "#a3b49a"),
        ),
        description="Blouse croisée, ajustable par un nœud sur le côté." + BROD,
    ),
    _modele(
        "Bakary",
        "Blouse homme",
        SAHEL,
        "blouses-medicales",
        "Coupe ajustée zippée, intérieur du col coloré.",
        fcfa(66.50),
        tailles=M_XXL,
        genre="homme",
        manches="courtes",
        couleurs=(BLANC, NOIR, BEIGE, OLIVE, SAUGE),
        description="Une poche poitrine et deux poches plaquées, liserés gris, longueur dos "
        "78 cm." + BROD,
    ),
    _modele(
        "Adama",
        "Tunique unisexe",
        SAHEL,
        "tuniques",
        "Coupe droite, col en V, deux poches.",
        fcfa(60.83),
        tailles=M_XXL,
        genre="mixte",
        manches="courtes",
        couleurs=(BLANC, NOIR, BEIGE, OLIVE, SAUGE),
        description="Une poche poitrine, une poche en bas à droite, longueur dos 70 cm." + BROD,
    ),
    _modele(
        "Kadiatou",
        "Pantalon femme",
        SAHEL,
        "pantalons",
        "Taille élastique avec cordon, quatre poches.",
        fcfa(62.50),
        tailles=S_XXL,
        genre="femme",
        description="Entrejambe 82 cm.",
    ),
    _modele(
        "Modibo",
        "Pantalon homme",
        SAHEL,
        "pantalons",
        "Coupe de ville, taille réglable et fermeture éclair.",
        fcfa(62.50),
        tailles=M_XXL,
        genre="homme",
        couleurs=(BLANC, NOIR, BEIGE, OLIVE, SAUGE),
        description="Deux poches à l'italienne devant, deux derrière. Entrejambe 85 cm.",
    ),
    # Bamako : la collection de référence
    _modele(
        "Aminata",
        "Blouse femme",
        BAMAKO,
        "blouses-medicales",
        "Coupe cintrée zippée, trois poches, fente dos. Notre meilleure vente.",
        fcfa(66.50),
        tailles=S_4XL,
        genre="femme",
        manches="courtes",
        couleurs=(BLANC, ARDOISE, FRAMBOISE, KAKI, BLEU_CIEL, CASSIS),
        description="Va à toutes les silhouettes, longueur dos 72 cm. Existe aussi en "
        "manches longues." + BROD,
    ),
    _modele(
        "Ibrahim",
        "Blouse homme",
        BAMAKO,
        "blouses-medicales",
        "Coupe ajustée zippée, intérieur du col coloré.",
        fcfa(66.50),
        tailles=M_XXL,
        genre="homme",
        manches="courtes",
        couleurs=(BLANC, ARDOISE, KAKI, BLEU_CIEL, CANARD, OCEAN),
        description="Une poche poitrine, deux poches plaquées, longueur dos 78 cm." + BROD,
    ),
    _modele(
        "Djeneba",
        "Blouse femme",
        BAMAKO,
        "blouses-medicales",
        "Fermeture asymétrique à pressions, grandes fentes sur les côtés.",
        fcfa(66.50),
        tailles=S_XXL,
        genre="femme",
        manches="courtes",
        couleurs=(ARDOISE, FRAMBOISE, SABLE, KAKI, BLEU_CIEL, CASSIS),
        description="Longueur dos 72 cm." + BROD,
    ),
    _modele(
        "Salif",
        "Blouse homme",
        BAMAKO,
        "blouses-medicales",
        "Fermeture à pressions, trois poches, soufflets d'aisance au dos.",
        fcfa(66.50),
        tailles=M_XXL,
        genre="homme",
        manches="courtes",
        couleurs=(BLANC, SABLE, KAKI, OCEAN, CANARD, CASSIS),
        description="Longueur dos 80 cm." + BROD,
    ),
    _modele(
        "Rokia",
        "Blouse femme",
        BAMAKO,
        "blouses-medicales",
        "Pressions discrètes, triple surpiqûre décorative au col.",
        fcfa(66.50),
        tailles=S_XXL,
        genre="femme",
        manches="courtes",
        couleurs=(BLANC, ARDOISE, ABRICOT, FRAMBOISE, SABLE, MARINE),
        description="Longueur dos 72 cm." + BROD,
    ),
    _modele(
        "Sékou",
        "Blouse homme",
        BAMAKO,
        "blouses-medicales",
        "Col droit, pressions, poche sur la manche.",
        fcfa(66.50),
        tailles=M_XXL,
        genre="homme",
        manches="courtes",
        couleurs=(BLANC, ARDOISE, KAKI, MARINE, BLEU_CIEL, CASSIS),
        description="Une poche poitrine, une poche manche et deux poches devant, longueur "
        "dos 78 cm." + BROD,
    ),
    _modele(
        "Boubacar",
        "Blouse unisexe",
        BAMAKO,
        "blouses-medicales",
        "Col mao, pressions, trois poches.",
        fcfa(66.50),
        tailles=S_XXL,
        genre="mixte",
        manches="courtes",
        couleurs=(BLANC, ARDOISE, FRAMBOISE, MARINE, BLEU_ROI, EMERAUDE),
        description="Longueur dos 78 cm. Existe aussi en manches longues." + BROD,
    ),
    _modele(
        "Issa",
        "Tunique unisexe",
        BAMAKO,
        "tuniques",
        "Coupe droite, col en V, deux poches.",
        fcfa(60.83),
        tailles=M_XXL,
        genre="mixte",
        manches="courtes",
        couleurs=(ARDOISE, FRAMBOISE, ANIS, KAKI, MARINE, CANARD),
        description="Une poche poitrine, une poche en bas à droite, longueur dos 70 cm." + BROD,
    ),
    _modele(
        "Tiéba",
        "Blouse grande taille",
        BAMAKO,
        "blouses-medicales",
        "Coupe droite et large, col droit, pressions.",
        fcfa(69.00),
        tailles=M_XXL,
        genre="mixte",
        manches="courtes",
        couleurs=(BLANC, KAKI, MARINE, OCEAN),
        description="Spécial grande taille : longueur dos 85 cm, trois poches." + BROD,
    ),
    _modele(
        "Kankou",
        "Pantalon femme",
        BAMAKO,
        "pantalons",
        "Coupe cheville, bas élastiqué.",
        fcfa(62.50),
        tailles=S_XXL,
        genre="femme",
        couleurs=(BLANC, ARDOISE, FRAMBOISE, SABLE, KAKI, MARINE),
    ),
    _modele(
        "Sali",
        "Pantalon cargo femme",
        BAMAKO,
        "pantalons",
        "Coupe cargo, poches sur les cuisses.",
        fcfa(62.50),
        tailles=S_XXL,
        genre="femme",
        couleurs=(BLANC, ARDOISE, KAKI, MARINE, BLEU_CIEL, CASSIS),
    ),
    _modele(
        "Coumba",
        "Pantalon femme",
        BAMAKO,
        "pantalons",
        "Taille élastique, coupe confort.",
        fcfa(54.17),
        tailles=S_XXL,
        genre="femme",
        couleurs=(BLANC, ARDOISE, ABRICOT, FRAMBOISE, ANIS, MARINE),
    ),
    _modele(
        "Lassina",
        "Pantalon homme",
        BAMAKO,
        "pantalons",
        "Taille élastique avec cordon, poches à l'italienne.",
        fcfa(62.50),
        tailles=M_XXL,
        genre="homme",
        couleurs=(BLANC, ARDOISE, SABLE, KAKI, MARINE, BLEU_CIEL),
    ),
    _modele(
        "Yacouba",
        "Pantalon homme",
        BAMAKO,
        "pantalons",
        "Taille réglable, fermeture éclair, poche sur la cuisse.",
        fcfa(62.50),
        tailles=M_XXL,
        genre="homme",
        couleurs=(BLANC, ARDOISE, SABLE, KAKI, MARINE, CANARD),
    ),
    # Bogolan : la version jean
    _modele(
        "Ibrahim",
        "Blouse homme",
        BOGOLAN,
        "blouses-medicales",
        "La blouse Ibrahim en jean souple.",
        fcfa(68.33),
        tailles=M_XXL,
        genre="homme",
        manches="courtes",
        description="Coupe ajustée, fermeture à pressions." + BROD,
    ),
    _modele(
        "Hawa",
        "Blouse femme",
        BOGOLAN,
        "blouses-medicales",
        "Blouse cintrée en jean souple.",
        fcfa(68.33),
        tailles=S_XXL,
        genre="femme",
        manches="courtes",
        description="Coupe cintrée, fermeture éclair." + BROD,
    ),
    # Ségou : tissu sport extensible
    _modele(
        "Fatou",
        "Tunique femme",
        SEGOU,
        "tuniques",
        "Coupe cintrée, tissu sport extensible.",
        fcfa(45.00),
        tailles=S_XXL,
        genre="femme",
        manches="courtes",
        description="Longueur dos 65 cm." + BROD,
    ),
    _modele(
        "Amadou",
        "Tunique homme",
        SEGOU,
        "tuniques",
        "Coupe droite, quatre poches dont une sur la manche.",
        fcfa(45.00),
        tailles=M_XXL,
        genre="homme",
        manches="courtes",
        couleurs=(GRIS, NOIR, VERT_MOUSSE, MARINE, BLEU_PETROLE),
        description="Longueur dos 72 cm." + BROD,
    ),
    _modele(
        "Safiatou",
        "Tunique femme",
        SEGOU,
        "tuniques",
        "Coupe cintrée, deux poches fantaisie devant.",
        fcfa(45.00),
        tailles=S_XXL,
        genre="femme",
        manches="courtes",
        description="Longueur dos 65 cm." + BROD,
    ),
    _modele(
        "Oumar",
        "Tunique homme",
        SEGOU,
        "tuniques",
        "Coupe droite, poche stylo zippée.",
        fcfa(45.00),
        tailles=M_XXL,
        genre="homme",
        manches="courtes",
        couleurs=(GRIS, NOIR, VERT_MOUSSE, MARINE, BLEU_PETROLE),
        description="Deux poches devant, une derrière, longueur dos 72 cm." + BROD,
    ),
    _modele(
        "Ramata",
        "Pantalon femme",
        SEGOU,
        "pantalons",
        "Taille élastique, cordon plat orange.",
        fcfa(45.00),
        tailles=S_XXL,
        genre="femme",
    ),
    _modele(
        "Drissa",
        "Pantalon homme",
        SEGOU,
        "pantalons",
        "Taille élastique, coupe confort.",
        fcfa(45.00),
        tailles=M_XXL,
        genre="homme",
        couleurs=(GRIS, NOIR, VERT_MOUSSE, MARINE, BLEU_PETROLE),
    ),
    # Accessoires (sans collection)
    _modele(
        "Yasal",
        "T-shirt",
        None,
        "gilets-polos",
        "T-shirt col rond, coton.",
        fcfa(10.00),
        tailles=("XXS", "XS", "S", "M", "L", "XL", "XXL", "3XL"),
        genre="mixte",
        manches="courtes",
        couleurs=(BLANC, NOIR, SAUGE, ROSE, MARINE),
        matiere="Coton",
    ),
    _modele(
        "Yasal",
        "Polo",
        None,
        "gilets-polos",
        "Polo maille piquée, femme ou homme.",
        fcfa(26.67),
        tailles=S_XXL,
        genre="mixte",
        manches="courtes",
        couleurs=(BLANC, NOIR, MARINE, BEIGE, BLEU_ROI),
        matiere="Maille piquée",
    ),
    _modele(
        "Yasal",
        "Veste softshell",
        None,
        "gilets-polos",
        "Veste coupe-vent légère, femme ou homme.",
        fcfa(40.33),
        tailles=S_XXL,
        genre="mixte",
        manches="longues",
        couleurs=(MARINE, ARDOISE, FORET, GRIS),
    ),
    _modele(
        "Yasal",
        "Veste polaire",
        None,
        "gilets-polos",
        "Polaire chaude, femme ou homme.",
        fcfa(31.66),
        tailles=S_XXL,
        genre="mixte",
        manches="longues",
        couleurs=(MARINE, GRIS, ROSE, SAUGE),
    ),
    _modele(
        "Yasal",
        "Gilet matelassé",
        None,
        "gilets-polos",
        "Gilet matelassé sans manches, femme ou homme.",
        fcfa(58.33),
        tailles=S_XXL,
        genre="mixte",
        couleurs=(NOIR, MARINE),
    ),
    _modele(
        "Yasal",
        "Baskets sans lacets",
        None,
        "chaussures",
        "Légères, faciles à enfiler, semelle antidérapante.",
        fcfa(60.00),
        tailles=POINTURES,
        genre="mixte",
        couleurs=(BLANC, NOIR, GRIS, BEIGE, AZUR, OLIVE),
    ),
    # Idées cadeaux : ce que l'on offre à une infirmière ou un infirmier sans connaître sa taille.
    _objet(
        "sac-cabas",
        "Sac cabas du soignant",
        "Grand cabas en toile épaisse, prénom brodé, poche intérieure.",
        9_000,
        couleurs=(BLEU_CIEL, ROSE_PALE, SAUGE),
        personnalisable=True,
        est_nouveau=True,
    ),
    _objet(
        "sac-a-dos",
        "Sac à dos de garde",
        "Compartiment pour la blouse, poche isolée pour les chaussures.",
        18_000,
        couleurs=(MARINE, SAUGE, ROSE),
    ),
    _objet(
        "sac-repas",
        "Sac repas isotherme",
        "Garde le repas au frais jusqu'à la pause, se nettoie d'un coup d'éponge.",
        8_500,
        couleurs=(PECHE, BLEU_CIEL),
    ),
    _objet(
        "gourde",
        "Gourde isotherme",
        "50 cl en inox, prénom gravé, de l'eau fraîche toute la garde.",
        7_500,
        couleurs=(BLEU_ROI, ROSE, SAUGE),
        personnalisable=True,
    ),
    _objet(
        "tasse",
        "Tasse de la pause",
        "Grande tasse en céramique pour le thé ou le café.",
        4_000,
        couleurs=(ROSE_PALE, BLANC),
    ),
    _objet(
        "carnet",
        "Carnet de garde",
        "Format poche, pages lignées, couverture lavable. Pour ses notes, jamais pour un patient.",
        3_000,
        couleurs=(PECHE, BLEU_CIEL, SAUGE),
    ),
    _objet(
        "agenda",
        "Agenda des gardes",
        "Une semaine par double page, avec les gardes à cocher.",
        6_500,
        couleurs=(FRAMBOISE, BLEU_ROI),
    ),
    _objet(
        "stylos",
        "Trio de stylos",
        "Trois stylos quatre couleurs à clip solide.",
        3_000,
        couleurs=(ROSE,),
    ),
    _objet(
        "porte-badge",
        "Porte-badge enrouleur",
        "Fil rétractable, clip métal, pochette transparente.",
        2_500,
        couleurs=(BLEU_ROI, ROSE, EMERAUDE),
    ),
    _objet(
        "tour-de-cou",
        "Tour de cou",
        "Ruban doux avec attache de sécurité et mousqueton.",
        2_500,
        couleurs=(BLEU_CIEL, ROSE),
    ),
    _objet(
        "organisateur",
        "Organisateur de poche",
        "Ciseaux, stylos et lampe rangés, il se glisse dans la poche de la blouse.",
        4_500,
        couleurs=(BLEU_CIEL, PECHE, NOIR),
    ),
    _objet(
        "chaussettes",
        "Chaussettes de garde",
        "Coton doux, tige haute, taille unique du 37 au 43.",
        2_500,
        couleurs=(ABRICOT, BLEU_ROI),
    ),
]


async def nombre(session: AsyncSession) -> int:
    return await session.scalar(select(func.count(Produit.id)).where(Produit.est_essai)) or 0


async def charger(session: AsyncSession) -> tuple[int, list[str]]:
    """Ajoute les produits d'essai manquants (même slug : pas recréé) ; renvoie le nombre de
    produits ajoutés et les rayons absents de la boutique (leurs produits sont sautés)."""
    rayons = {r.slug: r.id for r in await session.scalars(select(Rayon))}
    existants = set(await session.scalars(select(Produit.slug)))
    ajoutes, absents = 0, set()
    for d in PRODUITS:
        if d["rayon"] not in rayons:
            absents.add(d["rayon"])
            continue
        if d["slug"] in existants:
            continue
        produit = Produit(
            slug=d["slug"],
            nom=d["nom"],
            resume=d["resume"],
            description=d["description"],
            rayon_id=rayons[d["rayon"]],
            categorie_reglementaire="libre",
            personnalisable=d["personnalisable"],
            prix_public=d["prix_public"],
            prix_pro=d["prix_pro"],
            delai_jours=d["delai"],
            poste_atelier=poste(d),
            metiers=d["metiers"],
            genre=d["genre"],
            manches=d["manches"],
            collection=d["collection"],
            matiere=d["matiere"],
            entretien=d["entretien"],
            est_nouveau=d["est_nouveau"],
            paliers=d["paliers"],
            est_actif=False,
            est_essai=True,
        )
        produit.variantes = variantes(d)
        session.add(produit)
        ajoutes += 1
    await session.flush()
    return ajoutes, sorted(absents)


async def effacer(session: AsyncSession) -> int:
    """Retire tous les produits d'essai (variantes et photos avec eux)."""
    retires = await nombre(session)
    essais = select(Produit.id).where(Produit.est_essai).scalar_subquery()
    await session.execute(delete(MouvementStock).where(MouvementStock.produit_id.in_(essais)))
    await session.execute(delete(Produit).where(Produit.est_essai))
    return retires
