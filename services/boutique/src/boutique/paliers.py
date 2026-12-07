"""Prix dégressifs : une remise en pourcentage sur le prix de la pièce, à partir d'une quantité.

La gestion les règle produit par produit (les prix de la papeterie se fixent avec l'imprimeur).
Une remise plutôt qu'un prix : elle vaut pour toutes les variantes (simple, dupliqué) et pour le
prix professionnel. La quantité qui compte est celle du produit dans toute la commande, toutes
variantes confondues : dix carnets, simples ou dupliqués, sont dix carnets. Le supplément du
logo n'est pas remisé.
"""

from collections.abc import Sequence

from pydantic import BaseModel, Field

MAX_PALIERS = 5
REMISE_MAX = 50  # au-delà, c'est un devis


class Palier(BaseModel):
    a_partir_de: int = Field(ge=2, le=100_000, description="Quantité à partir de laquelle")
    remise_pourcent: int = Field(ge=1, le=REMISE_MAX, description="Remise sur le prix, en %")


def verifier(paliers: Sequence[Palier]) -> str | None:
    """Motif du refus, ou None : au plus cinq paliers, seuils et remises strictement croissants."""
    if len(paliers) > MAX_PALIERS:
        return f"Au plus {MAX_PALIERS} paliers de prix"
    for avant, apres in zip(paliers, paliers[1:], strict=False):
        if apres.a_partir_de <= avant.a_partir_de:
            return "Les quantités des paliers doivent aller en croissant"
        if apres.remise_pourcent <= avant.remise_pourcent:
            return "Chaque palier doit donner une remise plus forte que le précédent"
    return None


def remise(paliers: Sequence[dict[str, int]], quantite: int) -> int:
    """Remise en % du palier atteint par cette quantité ; 0 sous le premier palier."""
    atteints = [p["remise_pourcent"] for p in paliers if quantite >= p["a_partir_de"]]
    return max(atteints, default=0)


def appliquer(prix: int, pourcent: int) -> int:
    """Prix de la pièce après remise, arrondi au franc le plus proche."""
    return prix - round(prix * pourcent / 100) if pourcent else prix
