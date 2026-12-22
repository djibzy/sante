"""Rayons du marché, types de boutique, et ce qui ne s'y vend pas."""

import re
import unicodedata

CATEGORIES: dict[str, str] = {
    "premiers-soins": "Premiers soins",
    "mesure": "Mesure",
    "bebe": "Bébé",
    "hygiene": "Hygiène",
    "naturel": "Naturel",
    "materiel-pro": "Matériel pro",
    "tenues": "Tenues",
    "papeterie": "Papeterie",
    "maison": "Maison",
}

TYPES_BOUTIQUE: dict[str, str] = {
    "pharmacie": "Pharmacie",
    "materiel": "Matériel médical",
    "nature": "Produits naturels",
    "epicerie": "Épicerie",
    "autre": "Autre boutique",
}

MOYENS_PAIEMENT: dict[str, str] = {
    "especes": "Espèces",
    "orange_money": "Orange Money",
    "moov_money": "Moov Money",
}

# Un médicament ne se vend pas en ligne (décision D10, décret n° 04-557), même par une
# pharmacie. Le vendeur le déclare pour chaque produit ; ces mots arrêtent les cas évidents,
# et l'équipe peut retirer le reste.
_MEDICAMENTS = re.compile(
    r"\b(medicaments?|paracetamol|doliprane|efferalgan|ibuprofene|aspirine|diclofenac|tramadol|"
    r"codeine|morphine|diazepam|amoxicilline|ampicilline|augmentin|ciprofloxacine|metronidazole|"
    r"cotrimoxazole|azithromycine|antibiotiques?|artemether|lumefantrine|coartem|artesunate|"
    r"quinine|insuline|metformine|amlodipine|corticoides?|dexamethasone|prednisolone|"
    r"levonorgestrel|misoprostol|vaccins?|serum antitetanique)\b"
)


def sans_accents(texte: str) -> str:
    decompose = unicodedata.normalize("NFKD", texte.lower())
    return "".join(c for c in decompose if not unicodedata.combining(c))


def nomme_un_medicament(*textes: str) -> bool:
    return any(_MEDICAMENTS.search(sans_accents(t)) for t in textes)


def slug(texte: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", sans_accents(texte)).strip("-")[:80] or "boutique"
