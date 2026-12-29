"""Listes fermées de l'annuaire : types de centre, communes, services.

Les mots du public sont à côté de chaque service : « dentiste » ou « accouchement » trouvent les
bons centres.
"""

import re
import unicodedata
from typing import NamedTuple

TYPES = {
    "cscom": "CSCom",
    "csref": "CSRéf",
    "hopital": "Hôpital",
    "clinique": "Clinique",
    "cabinet": "Cabinet",
    "pharmacie": "Pharmacie",
}

# Le découpage que les gens emploient. La loi n° 2023-005 du 13 mars 2023 l'a remplacé par sept
# arrondissements ; la fiche garde donc aussi le quartier, qui ne change pas.
COMMUNES = {
    "commune-1": "Commune I",
    "commune-2": "Commune II",
    "commune-3": "Commune III",
    "commune-4": "Commune IV",
    "commune-5": "Commune V",
    "commune-6": "Commune VI",
}

# Sud, ouest, nord, est : où un centre peut être placé. Le fond de carte couvre la même emprise
# (web/annuaire/app/utils/carte.ts et outils/carte.py).
EMPRISE = (12.48, -8.15, 12.78, -7.83)


class Service(NamedTuple):
    nom: str
    mots: str  # sans accents ni majuscules


SERVICES = {
    "urgences": Service("Urgences", "urgence urgences"),
    "consultation": Service(
        "Consultation", "consultation medecin docteur generaliste infirmier soins"
    ),
    "maternite": Service(
        "Maternité", "maternite accouchement grossesse enceinte sage-femme cpn gynecologue"
    ),
    # Le test du VIH, et lui seul : « dépistage » tout court enverrait vers une prise de tension.
    "depistage": Service("Dépistage VIH", "depistage depister test tests tester vih sida"),
    "vaccination": Service("Vaccination", "vaccination vaccin vaccins"),
    "enfants": Service("Enfants", "enfant enfants bebe pediatre pediatrie"),
    "dents": Service("Dents", "dent dents dentiste dentaire"),
    "yeux": Service("Yeux", "yeux oeil ophtalmologue ophtalmologie lunettes"),
    "analyses": Service("Analyses", "analyse analyses laboratoire labo"),
    "imagerie": Service("Radio, écho", "radio radiographie echo echographie scanner imagerie"),
    "medicaments": Service("Médicaments", "medicament medicaments pharmacie"),
}

# Ce qu'une personne peut signaler : une liste fermée, sans texte libre. Personne n'écrit ainsi
# son nom ni une information de santé.
MOTIFS_SIGNALEMENT = {
    "telephone": "Le téléphone ne marche pas",
    "horaires": "Les horaires sont faux",
    "services": "Un service n'est pas proposé",
    "lieu": "Le lieu est faux",
    "ferme": "Le centre est fermé définitivement",
}


def simplifier(texte: str) -> str:
    """Sans accents ni majuscules : « Œil » devient « oeil »."""
    texte = texte.lower().replace("œ", "oe").replace("’", "'")
    return "".join(c for c in unicodedata.normalize("NFD", texte) if not unicodedata.combining(c))


# « Pharmacie de garde », « clinique de nuit » : ouvert après minuit, d'après les horaires. Le tour
# de garde de la semaine n'est pas connu de l'annuaire.
MOTS_DE_NUIT = {"garde", "gardes", "nuit", "nuits"}
_SANS_ARRET = re.compile(r"\b24 ?h?(eures)? ?(/|sur) ?24 ?h?\b|\b24 ?h\b")
_COMMUNE = re.compile(
    r"\bcommunes? ?(?:n[°o] ?)?(vi|iv|v|i{1,3}|[1-6]|un|une|deux|trois|quatre|cinq|six)\b"
)
_NUMEROS = {
    **{"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6},
    **{"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6},
}


def extraire_commune(texte: str) -> tuple[str, str | None]:
    """« gynecologue commune 3 » donne « gynecologue » et « commune-3 ». Texte déjà simplifié."""
    trouve = _COMMUNE.search(texte)
    if trouve is None:
        return texte, None
    numero = trouve[1]
    code = f"commune-{_NUMEROS.get(numero, numero)}"
    return f"{texte[: trouve.start()]} {texte[trouve.end() :]}", code


def sans_arret_en_nuit(texte: str) -> str:
    """« 24h/24 » se cherche comme « nuit »."""
    return _SANS_ARRET.sub(" nuit ", texte)


def services_du_mot(mot: str) -> list[str]:
    """Les services qu'un mot désigne ; son début suffit, à partir de quatre lettres."""
    return [
        code
        for code, service in SERVICES.items()
        if any(m == mot or (len(mot) >= 4 and m.startswith(mot)) for m in service.mots.split())
    ]


def types_du_mot(mot: str) -> list[str]:
    return [
        code
        for code, nom in TYPES.items()
        if simplifier(nom) == mot or (len(mot) >= 4 and simplifier(nom).startswith(mot))
    ]
