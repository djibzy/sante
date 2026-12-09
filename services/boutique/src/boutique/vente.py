"""Aides à la vente sur la fiche et au panier : stock restant, articles qui vont ensemble,
suggestions de recherche.

Stock restant (niveau moins ce que réserve une commande confirmée) : seulement pour un
article vendu tel quel (``est_en_stock``) dont l'équipe tient vraiment le stock, c'est-à-dire
qui a au moins un mouvement de stock. Sans inventaire saisi, la fiche ne dit rien, plutôt que
d'annoncer un faux « épuisé ». Le nombre exact n'est montré qu'à ``vues.PEU`` pièces ou
moins : au-delà, « En stock » suffit. Un article épuisé reste commandable, avec son délai de
réapprovisionnement (``atelier.delais``).

Pour un produit d'essai (mode aperçu du propriétaire), le stock n'existe pas : un niveau
d'exemple, toujours le même pour une variante, montre ce que verront les clients.
"""

import zlib
from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager, selectinload

from boutique.apercu import produit_visible
from boutique.atelier.stock import est_en_stock, reserves
from boutique.models import CATEGORIE_LIBRE, MouvementStock, Produit, Rayon


def _niveau_exemple(sku: str) -> int:
    """Niveau d'exemple d'un produit d'essai : un épuisé, quelques « plus que », le reste en
    stock."""
    return [0, 2, 4, 12, 20, 30][zlib.crc32(sku.encode()) % 6]


async def niveaux_du_produit(
    session: AsyncSession, produit: Produit
) -> dict[UUID | None, int] | None:
    """Niveau de stock par variante (``None`` : le produit sans variante), ou ``None`` si le
    stock de ce produit n'est pas tenu."""
    if produit.est_essai:
        if produit.poste_atelier is not None or not produit.vendable_en_ligne:
            return None
        return {v.id: _niveau_exemple(v.sku) for v in produit.variantes} or {
            None: _niveau_exemple(produit.slug)
        }
    if not est_en_stock(produit):
        return None
    lignes = (
        await session.execute(
            select(MouvementStock.variante_id, func.sum(MouvementStock.quantite))
            .where(MouvementStock.produit_id == produit.id)
            .group_by(MouvementStock.variante_id)
        )
    ).all()
    if not lignes:
        return None
    # Ce qui est promis à une commande confirmée, pas encore préparée, n'est plus à vendre.
    reservees = await reserves(session, {produit.id})
    return {variante: int(n) - reservees.get((produit.id, variante), 0) for variante, n in lignes}


# Rayons qui se portent ensemble (la tunique et son pantalon) : proposés avant les autres. Les
# rayons de la démonstration ; un rayon absent de cette liste garde l'ordre par métiers.
PAIRES = {
    "tuniques": ("pantalons", "chaussures"),
    "blouses-medicales": ("pantalons", "chaussures"),
    "pantalons": ("tuniques", "blouses-medicales"),
    "tenues-de-bloc": ("chaussures", "accessoires"),
    "chaussures": ("pantalons", "tuniques"),
    "gilets-polos": ("pantalons",),
}


async def complements(
    session: AsyncSession, produit: Produit, apercu: bool, nombre: int = 4
) -> Sequence[Produit]:
    """Articles d'autres rayons qui vont avec celui-ci : même collection d'abord (la tunique
    et le pantalon Djoliba), puis mêmes métiers. Un par rayon avant d'en prendre un second,
    pour proposer une tenue complète plutôt que trois blouses. Jamais un article sans prix en
    ligne, ni de papeterie à en-tête (elle demande une saisie sur sa fiche). ``produit`` vient
    avec son rayon chargé."""
    meme_collection = Produit.collection == produit.collection if produit.collection else None
    proches = [c for c in (meme_collection,) if c is not None]
    if produit.metiers:
        proches.append(Produit.metiers.overlap(produit.metiers))
    if not proches:
        return []
    candidats = (
        (
            await session.execute(
                select(Produit)
                .join(Produit.rayon)
                .options(
                    contains_eager(Produit.rayon),
                    selectinload(Produit.images),
                    selectinload(Produit.variantes),
                )
                .where(
                    produit_visible(apercu),
                    Rayon.est_actif,
                    Produit.id != produit.id,
                    Produit.rayon_id != produit.rayon_id,
                    Produit.categorie_reglementaire == CATEGORIE_LIBRE,
                    Produit.prix_public.is_not(None),
                    Produit.en_tete.is_(None),
                    or_(*proches),
                )
            )
        )
        .scalars()
        .all()
    )
    # Le plus proche d'abord, puis le mieux noté, puis par nom (ordre stable).
    paires = PAIRES.get(produit.rayon.slug, ())
    tries = sorted(
        candidats,
        key=lambda c: (
            -(bool(produit.collection) and c.collection == produit.collection),
            -(c.rayon.slug in paires),
            -len(set(c.metiers) & set(produit.metiers)),
            -c.nombre_avis,
            c.nom,
        ),
    )
    choisis: list[Produit] = []
    rayons: set[UUID] = set()
    for tour in (1, 2):
        for candidat in tries:
            if len(choisis) >= nombre:
                return choisis
            if candidat in choisis or (tour == 1 and candidat.rayon_id in rayons):
                continue
            choisis.append(candidat)
            rayons.add(candidat.rayon_id)
    return choisis
