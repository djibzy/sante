"""Prix d'un panier, calculés par le serveur à partir du catalogue en vigueur.

Le navigateur n'envoie que des identifiants et des quantités : aucun prix venant du client
n'est jamais repris, sauf ceux qu'un membre de l'équipe fixe dans un devis.
"""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from boutique import broderie, logos, paliers, papeterie
from boutique.commandes.cycle import ModeLivraison
from boutique.creations import Creation
from boutique.logos import Emplacement
from boutique.models import Produit, Variante, ZoneLivraison

PHARMACIEN = "délivré par notre pharmacien partenaire, il ne peut pas être commandé en ligne"
INDISPONIBLE = "ce produit n'est plus disponible"
ESSAI = "produit d'essai du mode aperçu, il ne peut pas être commandé"
VARIANTE_REQUISE = "choisissez une taille ou une variante"
VARIANTE_INDISPONIBLE = "cette variante n'est plus disponible"


@dataclass(frozen=True)
class Demande:
    produit_id: UUID
    variante_id: UUID | None
    quantite: int
    personnalisation: str | None = None
    logo: str | None = None  # jeton du logo envoyé (boutique.logos)
    emplacement_logo: str | None = None
    en_tete: papeterie.EnTete | None = None  # papeterie : ce qui s'imprime en haut des feuilles
    numero_debut: int | None = None  # papeterie numérotée : premier numéro voulu
    fil: str | None = None  # broderie : couleur du fil et écriture (boutique.broderie)
    ecriture: str | None = None
    creation: Creation | None = None  # dessin fait dans un outil du site
    sur_devis: bool = False  # le client demande autre chose que ce que le catalogue tarife


@dataclass(frozen=True)
class LigneTarifee:
    produit_id: UUID
    variante_id: UUID | None
    produit_slug: str | None
    libelle: str
    sku: str | None
    quantite: int
    prix_unitaire: int | None
    personnalisation: str | None
    delai_jours: int
    poste: str | None = None  # poste de l'atelier qui fabrique l'article
    motif: str | None = None  # renseigné quand la ligne ne peut pas être commandée
    logo: str | None = None
    emplacement_logo: str | None = None
    prix_logo: int | None = None  # supplément du logo, par pièce, compris dans prix_unitaire
    remise_quantite: int = 0  # remise du palier atteint, en %, comprise dans prix_unitaire
    en_tete: dict[str, str | None] | None = None
    numero_debut: int | None = None
    numero_fin: int | None = None
    essai: bool = False  # produit d'essai ou à publier, chiffré en mode aperçu seulement
    creation: dict[str, Any] | None = None
    a_chiffrer: bool = False  # sans prix de catalogue : devis seulement
    fil: str | None = None
    ecriture: str | None = None
    cout_unitaire: int | None = None  # prix de revient, jamais montré au client
    # De quoi montrer l'article choisi au panier : sa couleur et, si elle existe, sa photo.
    couleur: str | None = None
    couleur_hex: str | None = None
    genre: str | None = None
    image: str | None = None

    @property
    def commandable(self) -> bool:
        return self.motif is None

    @property
    def montant(self) -> int:
        return (self.prix_unitaire or 0) * self.quantite if self.commandable else 0


def aujourd_hui() -> date:
    return datetime.now(UTC).date()  # le Mali est à l'heure UTC toute l'année


def libelle(produit: Produit, variante: Variante | None) -> str:
    return f"{produit.nom} – {variante.libelle}" if variante else produit.nom


def photo_de(produit: Produit, variante: Variante | None) -> str | None:
    """Photo de l'article dans la couleur choisie ; rien plutôt qu'une photo d'une autre couleur."""
    couleur = variante.couleur if variante else None
    if couleur is None:
        return produit.images[0].url if produit.images else None
    return next((i.url for i in produit.images if i.couleur == couleur), None)


def prix_catalogue(produit: Produit, variante: Variante | None, professionnel: bool) -> int | None:
    """Prix professionnel s'il existe et que l'acheteur y a droit, sinon prix de la variante,
    sinon prix public. Aucun prix pour un article du domaine pharmaceutique."""
    if not produit.vendable_en_ligne:
        return None
    if professionnel and produit.prix_pro is not None:
        return produit.prix_pro
    if variante is not None and variante.prix is not None:
        return variante.prix
    return produit.prix_public


def prix_au_palier(
    produit: Produit, variante: Variante | None, professionnel: bool, quantite_produit: int
) -> tuple[int | None, int]:
    """Prix catalogue de la pièce, remise du palier de quantité comprise, et cette remise (%)."""
    prix = prix_catalogue(produit, variante, professionnel)
    if prix is None:
        return None, 0
    pourcent = paliers.remise(produit.paliers, quantite_produit)
    return paliers.appliquer(prix, pourcent), pourcent


def quantites(lignes: Iterable[tuple[UUID | None, int]]) -> Counter[UUID]:
    """Quantité de chaque produit dans toute la commande, toutes variantes confondues."""
    total: Counter[UUID] = Counter()
    for produit_id, quantite in lignes:
        if produit_id is not None:
            total[produit_id] += quantite
    return total


async def charger_produits(session: AsyncSession, ids: Iterable[UUID]) -> dict[UUID, Produit]:
    requete = (
        select(Produit)
        .options(selectinload(Produit.variantes), selectinload(Produit.images))
        .where(Produit.id.in_(set(ids)))
    )
    return {p.id: p for p in (await session.execute(requete)).scalars()}


def tarifer_ligne(
    demande: Demande,
    produit: Produit | None,
    professionnel: bool,
    prix_logos: Mapping[str, int | None] | None = None,
    quantite_produit: int | None = None,
    apercu: bool = False,
) -> LigneTarifee:
    """Tarife une ligne ; quantite_produit est la quantité du produit dans toute la commande
    (paliers de prix), la quantité de la ligne à défaut. En mode aperçu (propriétaire), un
    produit d'essai est chiffré comme un autre ; hors aperçu, il n'est jamais commandable."""
    # Un article à publier se comporte comme un produit d'essai tant qu'il n'est pas en ligne.
    essai = produit is not None and not produit.est_actif
    essai = essai and produit is not None and (produit.est_essai or produit.a_publier)
    if produit is None or not (produit.est_actif or (apercu and essai)):
        return LigneTarifee(
            produit_id=demande.produit_id,
            variante_id=demande.variante_id,
            produit_slug=produit.slug if produit else None,
            libelle=produit.nom if produit else "Produit inconnu",
            sku=None,
            quantite=demande.quantite,
            prix_unitaire=None,
            personnalisation=None,
            delai_jours=0,
            motif=ESSAI if essai else INDISPONIBLE,
        )
    actives = [v for v in produit.variantes if v.est_active]
    variante = next((v for v in produit.variantes if v.id == demande.variante_id), None)
    motif = None
    if not produit.vendable_en_ligne:
        motif = PHARMACIEN
    elif demande.variante_id is None and actives:
        motif = VARIANTE_REQUISE
    elif demande.variante_id is not None and (variante is None or not variante.est_active):
        motif = VARIANTE_INDISPONIBLE
    else:
        motif = papeterie.motif(produit.en_tete, demande.en_tete)
    en_tete = papeterie.a_garder(produit.en_tete, demande.en_tete)
    numeros = papeterie.plage(produit.feuillets_numerotes, demande.quantite, demande.numero_debut)
    if numeros and numeros[1] > papeterie.NUMERO_MAX:
        motif = motif or papeterie.PLAGE_TROP_LONGUE
    personnalisation = (demande.personnalisation or "").strip() or None
    if not produit.personnalisable:
        personnalisation = None
    brode = personnalisation is not None and produit.poste_atelier == broderie.POSTE
    if brode and broderie.trop_long(personnalisation):
        motif = motif or broderie.TROP_LONG
    logo = demande.logo if produit.personnalisable else None
    emplacement = (demande.emplacement_logo or Emplacement.POITRINE) if logo else None
    prix, remise = prix_au_palier(
        produit, variante, professionnel, quantite_produit or demande.quantite
    )
    # Le logo s'ajoute au prix de la pièce quand la gestion en a fixé le prix ; sinon il est
    # confirmé au téléphone.
    a_chiffrer = produit.vendable_en_ligne and (
        prix is None
        or demande.sur_devis
        or (demande.creation is not None and demande.creation.hors_tarif())
    )
    if a_chiffrer:
        prix, remise = None, 0
    prix_logo = (prix_logos or {}).get(emplacement) if emplacement and prix is not None else None
    return LigneTarifee(
        produit_id=produit.id,
        variante_id=variante.id if variante else None,
        produit_slug=produit.slug,
        libelle=libelle(produit, variante),
        sku=variante.sku if variante else None,
        quantite=demande.quantite,
        prix_unitaire=prix + (prix_logo or 0) if prix is not None else None,
        personnalisation=personnalisation,
        delai_jours=produit.delai_jours,
        poste=produit.poste_atelier,
        motif=motif,
        logo=logo,
        emplacement_logo=emplacement,
        prix_logo=prix_logo,
        remise_quantite=remise,
        en_tete=en_tete,
        numero_debut=numeros[0] if numeros else None,
        numero_fin=numeros[1] if numeros else None,
        essai=essai,
        fil=demande.fil if brode else None,
        ecriture=demande.ecriture if brode else None,
        cout_unitaire=produit.prix_revient,
        couleur=variante.couleur if variante else None,
        couleur_hex=variante.couleur_hex if variante else None,
        genre=produit.genre,
        image=photo_de(produit, variante),
        creation=demande.creation.model_dump() if demande.creation else None,
        a_chiffrer=a_chiffrer,
    )


async def tarifer(
    session: AsyncSession, demandes: Sequence[Demande], professionnel: bool, apercu: bool = False
) -> list[LigneTarifee]:
    produits = await charger_produits(session, (d.produit_id for d in demandes))
    prix_logos = await logos.prix(session) if any(d.logo for d in demandes) else None
    total = quantites((d.produit_id, d.quantite) for d in demandes)
    return [
        tarifer_ligne(
            d, produits.get(d.produit_id), professionnel, prix_logos, total[d.produit_id], apercu
        )
        for d in demandes
    ]


def frais_de_livraison(mode: ModeLivraison, zone: ZoneLivraison | None) -> int:
    return zone.frais if mode == ModeLivraison.LIVRAISON and zone is not None else 0


def jours_de_transport(mode: ModeLivraison, zone: ZoneLivraison | None) -> int:
    return zone.delai_jours if mode == ModeLivraison.LIVRAISON and zone is not None else 0
