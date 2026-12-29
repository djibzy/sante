"""Mise en forme des produits pour l'API publique (prix masqués pour le pharmaceutique)."""

from typing import Any
from uuid import UUID

from boutique.config import ParametresBoutique
from boutique.models import ImageProduit, Produit
from boutique.paliers import Palier
from boutique.schemas import (
    Couleur,
    Disponibilite,
    ImagePublique,
    ProduitDetail,
    ProduitResume,
    VariantePublique,
)

PEU = 5  # à partir de ce nombre de pièces ou moins : « Plus que 3 » (boutique.vente)


def qualifier(niveau: int) -> tuple[Disponibilite, int | None]:
    if niveau <= 0:
        return "epuise", None
    if niveau <= PEU:
        return "peu", niveau
    return "en_stock", None


ORDRE_TAILLES = ["XXS", "XS", "S", "M", "L", "XL", "XXL", "XXXL", "4XL"]


def rang_taille(taille: str) -> tuple[int, float, str]:
    """XS < S < M … puis les pointures dans l'ordre des nombres."""
    if taille in ORDRE_TAILLES:
        return (0, ORDRE_TAILLES.index(taille), taille)
    try:
        return (1, float(taille.replace(",", ".")), taille)
    except ValueError:
        return (2, 0, taille)


def _prix_visible(produit: Produit, prix: int | None) -> int | None:
    return prix if produit.vendable_en_ligne else None


def vue_image(image: ImageProduit) -> ImagePublique:
    return ImagePublique(
        url=image.url, texte_alternatif=image.texte_alternatif, couleur=image.couleur
    )


def vers_resume(produit: Produit) -> ProduitResume:
    image = produit.images[0] if produit.images else None
    actives = [v for v in produit.variantes if v.est_active]
    couleurs: dict[str, str | None] = {}
    for variante in actives:
        if variante.couleur and variante.couleur not in couleurs:
            couleurs[variante.couleur] = variante.couleur_hex
    tailles = sorted({v.taille for v in actives if v.taille}, key=rang_taille)
    return ProduitResume(
        id=produit.id,
        slug=produit.slug,
        nom=produit.nom,
        resume=produit.resume,
        rayon_slug=produit.rayon.slug,
        rayon_nom=produit.rayon.nom,
        categorie_reglementaire=produit.categorie_reglementaire,
        vendable_en_ligne=produit.vendable_en_ligne,
        personnalisable=produit.personnalisable,
        prix_public=_prix_visible(produit, produit.prix_public),
        prix_pro=_prix_visible(produit, produit.prix_pro),
        prix_avant_promo=_prix_visible(produit, produit.prix_avant_promo),
        promo_jusqu_au=produit.promo_jusqu_au if produit.prix_avant_promo else None,
        image=vue_image(image) if image else None,
        genre=produit.genre,
        metiers=produit.metiers,
        collection=produit.collection,
        est_nouveau=produit.est_nouveau,
        couleurs=[Couleur(nom=nom, hex=teinte) for nom, teinte in couleurs.items()],
        tailles=tailles,
        delai_jours=produit.delai_jours,
        fabrique_sur_commande=produit.poste_atelier is not None,
        note_moyenne=round(produit.somme_notes / produit.nombre_avis, 1)
        if produit.nombre_avis
        else None,
        nombre_avis=produit.nombre_avis,
        est_essai=produit.est_essai,
        a_publier=produit.a_publier and not produit.est_actif,
        prix_sur_demande=produit.vendable_en_ligne and produit.prix_public is None,
        modeles_outil=produit.modeles_outil,
    )


def vers_detail(
    produit: Produit,
    regle: ParametresBoutique | None = None,
    niveaux: dict[UUID | None, int] | None = None,
) -> ProduitDetail:
    """``niveaux`` : stock par variante (``boutique.vente.niveaux_du_produit``), si tenu."""

    def stock(variante_id: UUID | None) -> dict[str, Any]:
        if niveaux is None:
            return {}
        disponibilite, restant = qualifier(niveaux.get(variante_id, 0))
        return {"disponibilite": disponibilite, "restant": restant}

    variantes = [
        VariantePublique(
            **stock(v.id),
            id=v.id,
            sku=v.sku,
            libelle=v.libelle,
            taille=v.taille,
            couleur=v.couleur,
            couleur_hex=v.couleur_hex,
            prix=_prix_visible(produit, v.prix if v.prix is not None else produit.prix_public),
        )
        for v in produit.variantes
        if v.est_active
    ]
    # Fait à la demande : toujours (poste de l'atelier soumis à l'acompte), ou s'il est
    # personnalisé. Sinon, rien à dire de l'acompte sur la fiche.
    toujours = regle is not None and produit.poste_atelier in regle.acompte_postes
    concerne = regle is not None and regle.acompte_pourcent > 0
    concerne = concerne and (toujours or produit.personnalisable)
    return ProduitDetail(
        **vers_resume(produit).model_dump(),
        description=produit.description,
        manches=produit.manches,
        matiere=produit.matiere,
        entretien=produit.entretien,
        variantes=variantes,
        images=[vue_image(i) for i in produit.images],
        acompte_pourcent=regle.acompte_pourcent if regle and concerne else None,
        acompte_toujours=concerne and toujours,
        paliers=[Palier.model_validate(p) for p in produit.paliers]
        if produit.vendable_en_ligne
        else [],
        en_tete=produit.en_tete,
        feuillets_numerotes=produit.feuillets_numerotes,
        **(stock(None) if not variantes else {}),
    )
