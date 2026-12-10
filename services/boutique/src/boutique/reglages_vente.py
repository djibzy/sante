"""Règles de vente réglées par le propriétaire dans la gestion : livraison offerte à partir
d'un montant d'articles, et délai pour échanger un article non personnalisé.

Valeurs prudentes tant que rien n'est réglé : pas de livraison offerte, et aucune promesse
d'échange chiffrée (les conditions de vente renvoient vers WhatsApp). Le montant qui compte pour
la livraison offerte est celui des articles après le code promo, frais exclus ; le retrait à la
boutique est toujours gratuit.
"""

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.models import ReglageBoutique

LIVRAISON_OFFERTE = "livraison_offerte_des"
ECHANGE = "echange_jours"


class ReglagesVente(BaseModel):
    livraison_offerte_des: int | None = Field(
        None,
        ge=1,
        le=10_000_000,
        description="Livraison offerte à partir de ce montant d'articles, en FCFA ; vide : jamais",
    )
    echange_jours: int | None = Field(
        None,
        ge=0,
        le=90,
        description="Jours pour échanger un article non personnalisé ; 0 : pas d'échange ; vide : "
        "règle pas encore fixée",
    )


def _entier(reglage: ReglageBoutique | None) -> int | None:
    if reglage is None or reglage.valeur is None:
        return None
    try:
        return int(reglage.valeur)
    except ValueError:
        return None


async def lire(session: AsyncSession) -> ReglagesVente:
    return ReglagesVente(
        livraison_offerte_des=_entier(await session.get(ReglageBoutique, LIVRAISON_OFFERTE)),
        echange_jours=_entier(await session.get(ReglageBoutique, ECHANGE)),
    )


async def ecrire(session: AsyncSession, nouveaux: ReglagesVente) -> ReglagesVente:
    """Enregistre les deux règles ; rend les valeurs d'avant, pour le journal."""
    avant = await lire(session)
    for cle, valeur in (
        (LIVRAISON_OFFERTE, nouveaux.livraison_offerte_des),
        (ECHANGE, nouveaux.echange_jours),
    ):
        texte = None if valeur is None else str(valeur)
        reglage = await session.get(ReglageBoutique, cle, with_for_update=True)
        if reglage is None:
            session.add(ReglageBoutique(cle=cle, valeur=texte))
        else:
            reglage.valeur = texte
    return avant


def frais_offerts(frais: int, montant_articles: int, seuil: int | None) -> int:
    """Frais de livraison une fois la livraison offerte appliquée."""
    return 0 if seuil is not None and montant_articles >= seuil else frais


def manque(montant_articles: int, seuil: int | None) -> int | None:
    """Ce qu'il manque pour la livraison offerte ; ``None`` sans livraison offerte."""
    if seuil is None:
        return None
    return max(0, seuil - montant_articles)
