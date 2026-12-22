"""Ce qu'un visiteur voit d'un produit, et la règle qui dit s'il est en vente."""

from typing import Any

from sqlalchemy import ColumnElement, and_, or_

from marche.models import (
    Boutique,
    Commande,
    Produit,
    SourceBoutique,
    StatutBoutique,
    StatutCommande,
)
from marche.schemas import BoutiqueVue, Choix, CommandeVue, ProduitVue

PEU = 5


def en_vente() -> ColumnElement[bool]:
    """Condition SQL ; la requête joint Produit.boutique."""
    return and_(
        Boutique.statut == StatutBoutique.OUVERTE,
        Boutique.en_pause.is_(False),
        Produit.est_visible,
        Produit.est_disponible,
        Produit.motif_retrait == "",
        # La même règle que Produit.attend_sa_photo.
        or_(Produit.photo != "", Boutique.source == SourceBoutique.BIBOU),
    )


def est_epuise(produit: Produit) -> bool:
    return produit.stock == 0 or (
        bool(produit.choix) and not any(c["disponible"] for c in produit.choix)
    )


def champs_produit(produit: Produit) -> dict[str, Any]:
    peu = produit.stock is not None and 0 < produit.stock <= PEU
    return {
        "id": produit.id,
        "nom": produit.nom,
        "description": produit.description,
        "categorie": produit.categorie,
        "prix": produit.prix,
        "photo": produit.photo,
        "choix": [Choix.model_validate(c) for c in produit.choix],
        "epuise": est_epuise(produit),
        "restant": produit.stock if peu else None,
        "boutique": BoutiqueVue.model_validate(produit.boutique),
    }


def vue_produit(produit: Produit) -> ProduitVue:
    return ProduitVue(**champs_produit(produit))


def vue_commande(commande: Commande) -> CommandeVue:
    vue = CommandeVue.model_validate(commande)
    vue.total = sum(
        p.total_produits + p.frais_livraison
        for p in vue.parts
        if p.statut != StatutCommande.ANNULEE
    )
    return vue
