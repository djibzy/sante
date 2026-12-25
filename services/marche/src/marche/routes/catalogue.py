"""Catalogue public : rayons, produits, boutiques."""

from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from marche import mannequin
from marche.messager import ecrire_equipe
from marche.models import Boutique, Produit, Signalement, StatutBoutique
from marche.referentiel import CATEGORIES, MOTIFS_SIGNALEMENT, nomme_un_medicament, sans_accents
from marche.routes import introuvable, parametres
from marche.schemas import (
    BoutiqueVue,
    CategorieVue,
    NouveauSignalement,
    PageProduits,
    ProduitDetail,
)
from marche.vues import champs_produit, en_vente, vue_produit
from socle.db import session_db
from socle.limites import LimiteDebit

routeur = APIRouter(prefix="/api/v1", tags=["catalogue"])
RESSEMBLANCE = 0.45  # noms proches : « Pèse-personne » et « Pèse personne mécanique »
# Quatre groupes de trois lettres sur dix en commun : « pansmant » trouve « pansements ».
FAUTE = 0.4
MOTS_VIDES = frozenset({
    "a", "au", "aux", "d", "de", "des", "du", "en", "et", "l", "la", "le", "les", "ou", "par",
    "pour", "sans", "sur", "un", "une",
})  # fmt: skip
SIGNALEMENTS = LimiteDebit("signalement", 20, 3600)


def _mots(q: str) -> list[str]:
    """Les mots utiles, sans accents ni marque du pluriel (le singulier est dans le pluriel, pas
    l'inverse)."""
    tous = sans_accents(q).split()[:8]
    mots = [m for m in tous if m not in MOTS_VIDES] or tous
    return [m[:-1] if len(m) > 3 and m[-1] in "sx" else m for m in mots][:6]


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
    quartier: str | None = Query(default=None, max_length=80),
    prix_min: int | None = Query(default=None, ge=0, le=50_000_000),
    prix_max: int | None = Query(default=None, ge=0, le=50_000_000),
    verifiee: bool = False,
    ouverte: bool = False,
    page: int = Query(default=1, ge=1, le=1000),
    par_page: int = Query(default=24, ge=1, le=60),
    session: AsyncSession = Depends(session_db),
) -> PageProduits:
    filtres: list[Any] = [en_vente()]
    if categorie:
        filtres.append(Produit.categorie == categorie)
    if boutique:
        filtres.append(Boutique.slug == boutique)
    if quartier:
        filtres.append(_simple(Boutique.quartier) == func.immutable_unaccent(quartier.lower()))
    if prix_min is not None:
        filtres.append(Produit.prix >= prix_min)
    if prix_max is not None:
        filtres.append(Produit.prix <= prix_max)
    if verifiee:
        filtres.append(Boutique.est_verifiee)
    if ouverte:
        filtres.append(
            Boutique.id.in_([b.id for b in await _ouvertes(session) if b.ouverte_maintenant])
        )
    mots = _mots(q or "")
    exacts = [
        or_(
            _contient(Produit.nom, mot),
            _contient(Produit.description, mot),
            _contient(Boutique.nom, mot),
        )
        for mot in mots
    ]

    async def compter(*conditions: Any) -> int:
        return (
            await session.scalar(
                select(func.count()).select_from(Produit).join(Produit.boutique).where(*conditions)
            )
            or 0
        )

    ordre: Any = {
        "nouveautes": Produit.cree_le.desc(),
        "prix_croissant": Produit.prix.asc(),
        "prix_decroissant": Produit.prix.desc(),
    }[tri]
    total = await compter(*filtres, *exacts)
    medicament = nomme_un_medicament(q or "")
    approchant = False
    if mots and not total and not medicament:
        # Rien avec ces mots : les noms les plus proches, une faute de frappe pardonnée.
        proches = [
            func.greatest(
                func.word_similarity(mot, _simple(Produit.nom)),
                func.word_similarity(mot, _simple(Boutique.nom)),
            )
            for mot in mots
        ]
        exacts = [p >= FAUTE for p in proches]
        total = await compter(*filtres, *exacts)
        approchant = total > 0
        if tri == "nouveautes":
            ordre = sum(proches[1:], proches[0]).desc()
    trouves = await session.scalars(
        select(Produit)
        .join(Produit.boutique)
        .options(contains_eager(Produit.boutique))
        .where(*filtres, *exacts)
        # Ce qui est épuisé passe après le reste.
        .order_by((func.coalesce(Produit.stock, 1) == 0), ordre, Produit.id)
        .offset((page - 1) * par_page)
        .limit(par_page)
    )
    return PageProduits(
        elements=[vue_produit(p) for p in trouves],
        total=total,
        page=page,
        par_page=par_page,
        approchant=approchant,
        medicament=medicament,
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


@routeur.post(
    "/produits/{produit_id}/signalement",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Signaler un produit à l'équipe",
    dependencies=[Depends(SIGNALEMENTS)],
)
async def signaler(
    produit_id: UUID,
    signalement: NouveauSignalement,
    request: Request,
    taches: BackgroundTasks,
    session: AsyncSession = Depends(session_db),
) -> None:
    produit = await session.scalar(
        select(Produit)
        .join(Produit.boutique)
        .options(contains_eager(Produit.boutique))
        .where(Produit.id == produit_id, en_vente())
    )
    if produit is None:
        raise introuvable("Produit")
    deja = await session.scalar(
        select(func.count())
        .select_from(Signalement)
        .where(Signalement.produit_id == produit_id, Signalement.traite_le.is_(None))
    )
    session.add(Signalement(produit_id=produit_id, motif=signalement.motif))
    await session.commit()
    if not deja:  # un seul message par produit, tant que l'équipe ne l'a pas regardé
        p = parametres(request)
        texte = (
            f"Un client signale « {produit.nom} » ({produit.boutique.nom}) : "
            f"{MOTIFS_SIGNALEMENT[signalement.motif]}. {p.url_publique}/equipe"
        )
        taches.add_task(ecrire_equipe, p, texte)


async def _ouvertes(session: AsyncSession) -> list[Boutique]:
    return list(
        await session.scalars(
            select(Boutique)
            .where(Boutique.statut == StatutBoutique.OUVERTE, Boutique.en_pause.is_(False))
            .order_by(Boutique.est_verifiee.desc(), Boutique.nom)
            .limit(200)
        )
    )


@routeur.get("/boutiques", summary="Boutiques ouvertes")
async def boutiques(session: AsyncSession = Depends(session_db)) -> list[BoutiqueVue]:
    return [BoutiqueVue.model_validate(b) for b in await _ouvertes(session)]


@routeur.get(
    "/mannequin/{nom}.webp",
    summary="Un vêtement de Bibou sans photo, porté par le mannequin",
    response_class=Response,
)
def image_du_mannequin(nom: str) -> Response:
    """« femme-pantalon-cargo-1f3a5f » : le genre, le vêtement, la couleur."""
    genre, _, reste = nom.partition("-")
    forme, _, teinte = reste.rpartition("-")
    image = mannequin.composer(genre, forme, teinte)
    if image is None:
        raise introuvable("Image")
    return Response(
        image, media_type="image/webp", headers={"Cache-Control": "public, max-age=604800"}
    )


@routeur.get("/boutiques/{slug}", summary="Une boutique")
async def boutique(slug: str, session: AsyncSession = Depends(session_db)) -> BoutiqueVue:
    trouvee = await session.scalar(select(Boutique).where(Boutique.slug == slug))
    if trouvee is None or not trouvee.est_en_vente:
        raise introuvable("Boutique")
    return BoutiqueVue.model_validate(trouvee)
