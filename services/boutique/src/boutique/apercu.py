"""Mode aperçu du propriétaire : voir le catalogue d'essai avant l'arrivée des vrais produits.

Un produit d'essai (``Produit.est_essai``) est toujours inactif : toutes les pages publiques,
les commandes, l'atelier, le stock et le catalogue imprimable l'ignorent déjà, comme tout
produit retiré. Le catalogue (rayons, métiers, liste, fiche) et le chiffrage du panier le
montrent en plus, quand l'appel porte ``?apercu=1`` et vient du propriétaire ; pour tout autre
visiteur, le paramètre ne change rien. Un produit d'essai n'est jamais commandable : le panier
le chiffre pour l'essai, mais la commande le refuse. Un article à publier (``a_publier``) se
voit de la même façon ; lui devient public quand le propriétaire le met en ligne.
"""

from typing import Any

from fastapi import Depends, Query, Response
from sqlalchemy import or_
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.equipe.autorisations import est_proprietaire
from boutique.models import Produit
from socle.db import session_db
from socle.security import Principal, principal_optionnel


async def apercu_actif(
    response: Response,
    apercu: bool = Query(
        False, description="Mode aperçu : produits d'essai compris (propriétaire seulement)"
    ),
    principal: Principal | None = Depends(principal_optionnel),
    session: AsyncSession = Depends(session_db),
) -> bool:
    """Dépendance : vrai seulement pour le propriétaire qui a demandé l'aperçu."""
    if not apercu or principal is None or not await est_proprietaire(session, principal):
        return False
    # Réponse propre à cette personne : ni le navigateur ni un relais ne la gardent.
    response.headers["Cache-Control"] = "private, no-store"
    return True


def produit_visible(apercu: bool) -> Any:
    """Condition SQL : un produit actif ; en mode aperçu, aussi les produits d'essai et ceux qui
    attendent d'être publiés."""
    if not apercu:
        return Produit.est_actif
    return or_(Produit.est_actif, Produit.est_essai, Produit.a_publier)
