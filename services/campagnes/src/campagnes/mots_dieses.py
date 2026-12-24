"""Le mot-dièse d'une campagne, quand elle n'a pas choisi le sien."""

import re

ARTICLES = {"le", "la", "les"}


def du_nom(nom: str) -> str:
    """« Le Relais Rouge » → « #RelaisRouge »."""
    mots = [m for m in re.split(r"[^\w]+", nom) if m and m.lower() not in ARTICLES]
    return "#" + "".join(m[:1].upper() + m[1:] for m in mots) if mots else ""
