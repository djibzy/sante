"""Catalogue public : rayons, produits, boutiques."""

from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from marche.models import Boutique, Produit, StatutBoutique
from marche.referentiel import CATEGORIES
from marche.routes import introuvable
from marche.schemas import BoutiqueVue, CategorieVue, PageProduits, ProduitDetail
from marche.vues import champs_produit, en_vente, vue_produit
from socle.db import session_db

routeur = APIRouter(prefix="/api/v1", tags=["catalogue"])
RESSEMBLANCE = 0.45  # noms proches : « Pèse-personne » et « Pèse personne mécanique »


def _simple(colonne: Any) -> Any:
    return func.immutable_unaccent(func.lower(colonne))


def _contient(colonne: Any, texte: str) -> Any:
    echappe = texte.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return _simple(colonne).like(func.immutable_unaccent(f"%{echappe.lower()}%"), escape="\\")


@routeur.get("/categories", summary="Rayons qui ont des produits en vente")
async def categories(session: AsyncSession = Depends(session_db)) -> list[CategorieVue]:
    lignes = await session.execute(
        select(
            Produit.categorie,
            func.count(),
            func.max(Produit.photo).filter(Produit.photo != ""),
        )
        .join(Produit.boutique)
        .where(en_vente())
        .group_by(Produit.categorie)
    )
    trouvees = {categorie: (nombre, photo or "") for categorie, nombre, photo in lignes.all()}
    return [
        CategorieVue(slug=slug, nom=nom, nombre=trouvees[slug][0], photo=trouvees[slug][1])
        for slug, nom in CATEGORIES.items()
        if slug in trouvees
    ]


@routeur.get("/produits", summary="Produits en vente, par rayon, boutique ou recherche")
async def produits(
    q: str | None = Query(default=None, max_length=100),
    categorie: str | None = Query(default=None, max_length=30),
    boutique: str | None = Query(default=None, max_length=100),
    tri: Literal["nouveautes", "prix_croissant", "prix_decroissant"] = "nouveautes",
    page: int = Query(default=1, ge=1, le=1000),
    par_page: int = Query(default=24, ge=1, le=60),
    session: AsyncSession = Depends(session_db),
) -> PageProduits:
    filtres: list[Any] = [en_vente()]
    if categorie:
        filtres.append(Produit.categorie == categorie)
    if boutique:
        filtres.append(Boutique.slug == boutique)
    for mot in (q or "").split()[:6]:
        filtres.append(
            or_(
                _contient(Produit.nom, mot),
                _contient(Produit.description, mot),
                _contient(Boutique.nom, mot),
            )
        )
    ordre: Any = {
        "nouveautes": Produit.cree_le.desc(),
        "prix_croissant": Produit.prix.asc(),
        "prix_decroissant": Produit.prix.desc(),
    }[tri]
    total = await session.scalar(
        select(func.count()).select_from(Produit).join(Produit.boutique).where(*filtres)
    )
    trouves = await session.scalars(
        select(Produit)
        .join(Produit.boutique)
        .options(contains_eager(Produit.boutique))
        .where(*filtres)
        # Ce qui est épuisé passe après le reste.
        .order_by((func.coalesce(Produit.stock, 1) == 0), ordre, Produit.id)
        .offset((page - 1) * par_page)
        .limit(par_page)
    )
    return PageProduits(
        elements=[vue_produit(p) for p in trouves], total=total or 0, page=page, par_page=par_page
    )


@routeur.get("/produits/{produit_id}", summary="Un produit, et qui d'autre le vend")
async def produit(produit_id: UUID, session: AsyncSession = Depends(session_db)) -> ProduitDetail:
    base = select(Produit).join(Produit.boutique).options(contains_eager(Produit.boutique))
    trouve = await session.scalar(base.where(Produit.id == produit_id, en_vente()))
    if trouve is None:
        raise introuvable("Produit")
    proche = func.similarity(_simple(Produit.nom), func.immutable_unaccent(trouve.nom.lower()))
    ailleurs = await session.scalars(
        base.where(
            en_vente(),
            Produit.boutique_id != trouve.boutique_id,
            Produit.categorie == trouve.categorie,
            proche >= RESSEMBLANCE,
        )
        .order_by(proche.desc(), Produit.prix)
        .limit(12)
    )
    return ProduitDetail(**champs_produit(trouve), ailleurs=[vue_produit(p) for p in ailleurs])


@routeur.get("/boutiques", summary="Boutiques ouvertes")
async def boutiques(session: AsyncSession = Depends(session_db)) -> list[BoutiqueVue]:
    lignes = await session.scalars(
        select(Boutique)
        .where(Boutique.statut == StatutBoutique.OUVERTE, Boutique.en_pause.is_(False))
        .order_by(Boutique.est_verifiee.desc(), Boutique.nom)
        .limit(200)
    )
    return [BoutiqueVue.model_validate(b) for b in lignes]


@routeur.get("/boutiques/{slug}", summary="Une boutique")
async def boutique(slug: str, session: AsyncSession = Depends(session_db)) -> BoutiqueVue:
    trouvee = await session.scalar(select(Boutique).where(Boutique.slug == slug))
    if trouvee is None or not trouvee.est_en_vente:
        raise introuvable("Boutique")
    return BoutiqueVue.model_validate(trouvee)
