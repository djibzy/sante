"""Ce qui protège l'auteur d'un message de groupe, et ce qui garde les patients hors des groupes.

La base ne garde jamais « tel professionnel a écrit ceci » : seulement une empreinte de son compte,
calculée avec une clé qui vit hors de la base (tirée de `PROFESSIONNELS_CLE_DIPLOMES`). Une copie de
la base, seule, ne nomme donc personne. Le serveur, lui, sait refaire l'empreinte d'un compte :
c'est ce qui permet de retirer son message, de l'effacer ou d'exclure son auteur, sans l'afficher.
Ce n'est pas un secret absolu : qui tient à la fois le serveur, la clé et la base peut refaire le
lien (docs/professionnels.md)."""

import hashlib
import hmac
import re
from uuid import UUID


class Sceau:
    def __init__(self, cle: bytes) -> None:
        self._cle = hmac.digest(cle, b"professionnels: groupes anonymes", hashlib.sha256)

    def empreinte(self, compte_id: UUID) -> str:
        """Du compte, pas de la fiche : effacer sa fiche puis la refaire ne lève pas une
        exclusion."""
        return hmac.new(self._cle, compte_id.bytes, hashlib.sha256).hexdigest()


# Ce qui désigne quelqu'un. Volontairement simple : un garde-fou contre l'oubli, pas une garantie ;
# la personne confirme elle-même, et les modérateurs veillent.
_INDICES = (
    (re.compile(r"[\w.+-]+@[\w-]+\.\w+"), "une adresse e-mail"),
    (re.compile(r"(?<!\d)(?:(?:\+|00)223[\s.-]?)?\d{2}(?:[\s.-]?\d{2}){3}(?!\d)"), "un numéro"),
    (
        re.compile(r"(?<!\d)\d{1,2}[/.-]\d{1,2}[/.-](?:19|20)\d{2}(?!\d)"),
        "une date précise",
    ),
    (
        re.compile(
            r"\b(?:M\.|Mr\.?|Mme\.?|Mlle\.?|[Mm]onsieur|[Mm]adame|[Mm]ademoiselle|"
            r"[Pp]atiente?\s+(?:nommée?|appelée?))\s+[A-ZÀ-Þ]"
        ),
        "le nom d'une personne",
    ),
)


def indice(texte: str) -> str | None:
    """Ce qui, dans ce texte, peut désigner une personne ; None si rien ne se voit."""
    return next((nom for motif, nom in _INDICES if motif.search(texte)), None)
