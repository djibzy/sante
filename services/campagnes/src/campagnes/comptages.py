"""Comptages agrégés. Un nombre de 0 à 4 pourrait désigner quelqu'un : il n'est jamais
enregistré, seulement « moins de 5 ». Un total n'est exact que si toutes ses parts le sont."""

from dataclasses import dataclass
from typing import Annotated, Any

from pydantic import PlainValidator, WithJsonSchema

PETIT = "moins de 5"
SEUIL = 5
MAXIMUM = 10**12
MESSAGE_PETIT = "Pour 0 à 4, choisissez « moins de 5 » sans enregistrer le nombre exact."


def valider(valeur: Any) -> int | str | None:
    if valeur is None or valeur == PETIT:
        return valeur
    if isinstance(valeur, bool) or not isinstance(valeur, int):
        raise ValueError("Nombre entier attendu, ou « moins de 5 »")
    if 0 <= valeur < SEUIL:
        raise ValueError(MESSAGE_PETIT)
    if valeur < 0 or valeur > MAXIMUM:
        raise ValueError("Nombre hors limites")
    return valeur


# Entier d'au moins 5, « moins de 5 », ou rien (non mesuré).
Comptage = Annotated[
    int | str | None,
    PlainValidator(valider),
    WithJsonSchema(
        {"anyOf": [{"type": "integer", "minimum": 5}, {"const": PETIT}, {"type": "null"}]}
    ),
]


def decomposer(valeur: int | str | None) -> tuple[int | None, bool]:
    """Pour les colonnes : (nombre exact ou rien, « moins de 5 » ?)."""
    if valeur == PETIT:
        return None, True
    return (valeur if isinstance(valeur, int) else None), False


def composer(nombre: int | None, petit: bool) -> int | str | None:
    return PETIT if petit else nombre


@dataclass
class Cumul:
    """Somme de comptages dont certains peuvent être « moins de 5 » ou absents."""

    somme: int = 0
    petits: int = 0
    connus: int = 0
    attendus: int = 0  # parts qui auraient pu être mesurées

    def ajouter(self, valeur: int | str | None) -> None:
        self.attendus += 1
        if valeur is None:
            return
        self.connus += 1
        if valeur == PETIT:
            self.petits += 1
        elif isinstance(valeur, int):
            self.somme += valeur

    def vue(self) -> dict[str, Any]:
        exact = self.connus > 0 and self.petits == 0 and self.connus == self.attendus
        if self.connus == 0:
            affichage = "Non mesuré"
        elif exact:
            affichage = str(self.somme)
        else:
            affichage = "Total exact indisponible"
        return {
            "valeur": self.somme if exact else None,
            "minimum_connu": self.somme,
            "petits": self.petits,
            "non_mesures": max(self.attendus - self.connus, 0),
            "parts": self.attendus,
            "exact": exact,
            "affichage": affichage,
        }
