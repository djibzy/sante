"""L'identifiant professionnel (« YP-26-0001 ») : le lire, comparer un nom à celui d'une fiche."""

import re
import unicodedata

_FORME = re.compile(r"^YP[\s-]*(\d{2})[\s-]*(\d{4,9})$")


def lire(texte: str) -> tuple[str, int] | None:
    """« yp 26 0001 » devient (« 26 », 1) ; None si ce n'en est pas un."""
    trouve = _FORME.match(texte.strip().upper())
    return (trouve[1], int(trouve[2])) if trouve else None


def _mots(nom: str) -> list[str]:
    sans_accent = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode()
    return sorted(re.findall(r"[a-z0-9]+", sans_accent.lower()))


def meme_nom(un: str, autre: str) -> bool:
    """Sans tenir compte des majuscules, des accents, ni de l'ordre du nom et du prénom."""
    return bool(_mots(un)) and _mots(un) == _mots(autre)
