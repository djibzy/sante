"""Favoris d'un compte : les mêmes articles sur chaque appareil où la personne se connecte."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from boutique.models import Favori, Produit
from socle.db import session_db
from socle.security import Principal, principal_requis

routeur = APIRouter(prefix="/api/v1", tags=["favoris"])


class Favoris(BaseModel):
    slugs: list[str] = Field(max_length=50, description="Le dernier ajouté d'abord")


async def _lire(session: AsyncSession, principal: Principal) -> Favoris:
    slugs = await session.scalars(
        select(Produit.slug)
        .join(Favori, Favori.produit_id == Produit.id)
        .where(Favori.client_id == principal.id)
        .order_by(Favori.rang)
    )
    return Favoris(slugs=list(slugs))


@routeur.get("/mes-favoris", summary="Mes favoris, le dernier ajouté d'abord")
async def lire(
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Favoris:
    return await _lire(session, principal)


@routeur.put("/mes-favoris", summary="Enregistrer mes favoris")
async def ecrire(
    donnees: Favoris,
    principal: Principal = Depends(principal_requis),
    session: AsyncSession = Depends(session_db),
) -> Favoris:
    """Remplace la liste ; un article disparu du catalogue est simplement oublié."""
    connus = {
        slug: identifiant
        for slug, identifiant in await session.execute(
            select(Produit.slug, Produit.id).where(Produit.slug.in_(donnees.slugs))
        )
    }
    await session.execute(delete(Favori).where(Favori.client_id == principal.id))
    gardes = [slug for slug in dict.fromkeys(donnees.slugs) if slug in connus]
    session.add_all(
        Favori(client_id=principal.id, produit_id=connus[slug], rang=rang)
        for rang, slug in enumerate(gardes)
    )
    await session.commit()
    return await _lire(session, principal)
