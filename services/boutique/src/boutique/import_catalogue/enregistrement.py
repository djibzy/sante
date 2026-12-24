"""Écriture du plan dans le catalogue, en une seule transaction."""

from pathlib import Path
from uuid import UUID

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession

from boutique import photos
from boutique.atelier.etats import MotifStock
from boutique.import_catalogue.plan import (
    ArticlePrevu,
    Catalogue,
    libelle_variante,
    sku_libre,
    slug_libre,
)
from boutique.import_catalogue.schemas import PhotoAEnvoyer, ResultatImport
from boutique.models import ImageProduit, JournalAudit, MouvementStock, Produit, Variante
from socle.audit import journaliser
from socle.ids import uuid7


def texte_alternatif(nom: str, couleur: str | None) -> str:
    return (f"{nom}, {couleur}" if couleur else nom)[:200]


async def enregistrer(
    session: AsyncSession,
    articles: list[ArticlePrevu],
    catalogue: Catalogue,
    dossier_medias: Path,
    acteur_id: UUID,
) -> ResultatImport:
    """Écrit les articles sans erreur. Les photos citées par leur nom ou leur lien restent à
    envoyer une par une (``a_envoyer``) : une connexion lente ne fait pas tout recommencer."""
    resultat = ResultatImport()
    slugs = {p.slug for p in catalogue.produits}
    mouvements: list[MouvementStock] = []
    for article in articles:
        if article.action in ("erreur", "inchange"):
            resultat.laisses += 1
            continue
        produit = _ecrire_produit(session, article, slugs)
        _ecrire_variantes(article, produit, catalogue.skus)
        mouvements += _mouvements(article, produit, acteur_id)
        await _ecrire_photos(article, produit, dossier_medias, resultat)
        if article.existant is None:
            resultat.crees += 1
        else:
            resultat.modifies += 1
        journaliser(
            session,
            JournalAudit,
            action="produit.cree" if article.existant is None else "produit.modifie",
            acteur_id=acteur_id,
            objet_type="produit",
            objet_id=produit.id,
            details={"import": True, "champs": sorted(article.champs)},
        )
    journaliser(
        session,
        JournalAudit,
        action="catalogue.importe",
        acteur_id=acteur_id,
        objet_type="catalogue",
        objet_id="produits",
        details={
            "crees": resultat.crees,
            "modifies": resultat.modifies,
            "photos": resultat.photos,
        },
    )
    await session.flush()  # articles et variantes d'abord : les mouvements y renvoient
    session.add_all(mouvements)
    await session.flush()
    return resultat


def _ecrire_produit(session: AsyncSession, article: ArticlePrevu, slugs: set[str]) -> Produit:
    if article.existant is not None:
        for champ, valeur in article.champs.items():
            setattr(article.existant, champ, valeur)
        return article.existant
    assert article.rayon is not None  # sans rayon, l'article est en erreur
    produit = Produit(
        id=uuid7(),
        slug=slug_libre(article.nom, slugs),
        nom=article.nom,
        rayon_id=article.rayon.id,
        variantes=[],
        images=[],
        **article.champs,
    )
    session.add(produit)
    return produit


def _ecrire_variantes(article: ArticlePrevu, produit: Produit, skus: set[str]) -> None:
    assert article.rayon is not None
    position = max((v.position for v in produit.variantes), default=-1)
    for prevue in article.variantes:
        if prevue.existante is None:
            position += 1
            prevue.existante = Variante(
                id=uuid7(),
                sku=sku_libre(produit.slug, prevue.couleur, prevue.taille, skus),
                libelle=libelle_variante(article.rayon, prevue.couleur, prevue.taille),
                taille=prevue.taille,
                couleur=prevue.couleur,
                couleur_hex=prevue.hex,
                prix=prevue.prix,
                position=position,
            )
            produit.variantes.append(prevue.existante)
        elif prevue.prix_donne:
            prevue.existante.prix = prevue.prix


def _mouvements(article: ArticlePrevu, produit: Produit, acteur_id: UUID) -> list[MouvementStock]:
    """Stock de départ ; une quantité nulle ne s'écrit pas (un mouvement ne vaut jamais zéro)."""
    quantites = [(v.existante.id, v.stock) for v in article.variantes if v.existante and v.stock]
    return [
        MouvementStock(
            produit_id=produit.id,
            variante_id=variante_id,
            quantite=quantite,
            motif=MotifStock.INVENTAIRE,
            note="Stock de départ, import Excel",
            acteur_id=acteur_id,
        )
        for variante_id, quantite in [*quantites, (None, article.stock)]
        if quantite
    ]


async def _ecrire_photos(
    article: ArticlePrevu, produit: Produit, dossier: Path, resultat: ResultatImport
) -> None:
    for photo in article.photos:
        if photo.donnees is None:
            resultat.a_envoyer.append(
                PhotoAEnvoyer(
                    produit_id=produit.id,
                    nom=article.nom,
                    couleur=photo.couleur,
                    fichier=photo.fichier,
                    lien=photo.lien,
                )
            )
            continue
        try:
            adresse = await run_in_threadpool(photos.enregistrer_unique, photo.donnees, dossier)
        except photos.PhotoRefusee as exc:
            resultat.alertes.append(f"{article.nom} : une photo collée est refusée ({exc})")
            continue
        produit.images.append(
            ImageProduit(
                url=adresse,
                texte_alternatif=texte_alternatif(article.nom, photo.couleur),
                couleur=photo.couleur,
                position=len(produit.images),
            )
        )
        resultat.photos += 1
