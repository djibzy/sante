from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from marche.models import ModeRemise, StatutBoutique, StatutCommande
from marche.referentiel import CATEGORIES, MOYENS_PAIEMENT, TYPES_BOUTIQUE
from socle.telephones import normaliser_telephone


def _parmi(connus: dict[str, str]) -> AfterValidator:
    def verifier(valeur: str) -> str:
        if valeur not in connus:
            raise ValueError("Valeur inconnue")
        return valeur

    return AfterValidator(verifier)


Categorie = Annotated[str, _parmi(CATEGORIES)]
TypeBoutique = Annotated[str, _parmi(TYPES_BOUTIQUE)]
Paiement = Annotated[str, _parmi(MOYENS_PAIEMENT)]
Telephone = Annotated[str, Field(max_length=30), AfterValidator(normaliser_telephone)]
# Tirée au hasard par le téléphone (128 bits) : elle ouvre le suivi de la commande.
Cle = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]


def _texte(minimum: int, maximum: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)


class _Lu(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Catalogue public -------------------------------------------------------------------------


class CategorieVue(BaseModel):
    slug: str
    nom: str
    nombre: int
    photo: str


class BoutiqueVue(_Lu):
    id: UUID
    slug: str
    nom: str
    type: str
    description: str
    quartier: str
    adresse: str
    horaires: str
    latitude: float | None
    longitude: float | None
    photo: str
    livre: bool
    retrait: bool
    frais_livraison: int
    delai_livraison: str
    est_verifiee: bool


class Choix(BaseModel):
    cle: str
    libelle: str
    prix: int
    disponible: bool = True


class ProduitVue(_Lu):
    id: UUID
    nom: str
    description: str
    categorie: str
    prix: int
    photo: str
    choix: list[Choix]
    epuise: bool = False
    restant: int | None = None  # donné seulement quand il en reste peu
    boutique: BoutiqueVue


class PageProduits(BaseModel):
    elements: list[ProduitVue]
    total: int
    page: int
    par_page: int


class ProduitDetail(ProduitVue):
    ailleurs: list[ProduitVue]  # le même genre de produit dans les autres boutiques


# --- Panier et commandes ----------------------------------------------------------------------


class LigneDemandee(BaseModel):
    produit_id: UUID
    choix: str | None = Field(default=None, max_length=200)
    quantite: int = Field(ge=1, le=100)


class PanierDemande(BaseModel):
    lignes: list[LigneDemandee] = Field(min_length=1, max_length=40)
    mode: ModeRemise = ModeRemise.LIVRAISON


class LigneChiffree(BaseModel):
    produit_id: UUID
    choix: str | None
    nom: str
    libelle_choix: str
    photo: str
    prix: int
    quantite: int
    probleme: str = ""


class PartChiffree(BaseModel):
    boutique: BoutiqueVue
    lignes: list[LigneChiffree]
    produits: int
    livraison: int
    probleme: str = ""


class PanierChiffre(BaseModel):
    parts: list[PartChiffree]
    # Lignes dont le produit n'existe plus : le téléphone les retire du panier.
    disparus: list[UUID]
    produits: int
    livraison: int
    total: int
    commandable: bool


class NouvelleCommande(PanierDemande):
    cle: Cle
    nom: Annotated[str, _texte(2, 120)]
    telephone: Telephone
    adresse: Annotated[str, _texte(0, 300)] = ""
    paiement: Paiement
    total_attendu: int  # celui que la personne a vu : un prix changé entre-temps se redemande


class LigneVue(_Lu):
    nom: str
    choix: str
    prix_unitaire: int
    quantite: int


class BoutiqueSuivi(_Lu):
    nom: str
    slug: str
    telephone: str  # donné à qui a commandé, pour s'arranger sur la remise
    quartier: str
    adresse: str
    horaires: str
    delai_livraison: str


class PartVue(_Lu):
    id: UUID
    statut: StatutCommande
    motif: str
    frais_livraison: int
    total_produits: int
    boutique: BoutiqueSuivi
    lignes: list[LigneVue]


class CommandeVue(_Lu):
    reference: str
    cree_le: datetime
    nom: str
    mode: ModeRemise
    adresse: str
    paiement: str
    parts: list[PartVue]
    total: int = 0


# --- Vendeur ----------------------------------------------------------------------------------


class FicheBoutique(BaseModel):
    nom: Annotated[str, _texte(2, 80)]
    type: TypeBoutique
    description: Annotated[str, _texte(0, 1000)] = ""
    quartier: Annotated[str, _texte(2, 80)]
    adresse: Annotated[str, _texte(0, 200)] = ""
    telephone: Telephone
    horaires: Annotated[str, _texte(0, 120)] = ""
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    livre: bool = True
    retrait: bool = True
    frais_livraison: int = Field(default=0, ge=0, le=50_000)
    delai_livraison: Annotated[str, _texte(0, 40)] = ""


class NouvelleBoutique(FicheBoutique):
    accepte_regles: bool  # ni médicament, ni promesse de guérison ; prix et stock tenus à jour


class ModificationBoutique(FicheBoutique):
    en_pause: bool = False


class BoutiqueVendeur(BoutiqueVue):
    telephone: str
    statut: StatutBoutique
    motif: str
    en_pause: bool
    source: str
    a_preparer: int = 0


class SaisieProduit(BaseModel):
    nom: Annotated[str, _texte(2, 200)]
    description: Annotated[str, _texte(0, 2000)] = ""
    categorie: Categorie
    prix: int = Field(ge=1, le=50_000_000)
    stock: int | None = Field(default=None, ge=0, le=1_000_000)
    est_visible: bool = True


class ProduitVendeur(_Lu):
    id: UUID
    nom: str
    description: str
    categorie: str
    prix: int
    stock: int | None
    photo: str
    choix: list[Choix]
    est_visible: bool
    est_disponible: bool
    motif_retrait: str


class BilanImport(BaseModel):
    crees: int
    modifies: int
    erreurs: list[str]


class CommandeVendeur(BaseModel):
    id: UUID
    reference: str
    statut: StatutCommande
    cree_le: datetime
    nom: str
    telephone: str
    mode: ModeRemise
    adresse: str
    paiement: str
    lignes: list[LigneVue]
    total_produits: int
    frais_livraison: int
    motif: str


class ChangementStatut(BaseModel):
    statut: Literal["prete", "remise", "annulee"]
    motif: Annotated[str, _texte(0, 300)] = ""


# --- Équipe -----------------------------------------------------------------------------------


class BoutiqueEquipe(BoutiqueVendeur):
    cree_le: datetime
    nombre_produits: int = 0


class DecisionBoutique(BaseModel):
    statut: Literal["ouverte", "suspendue", "refusee"]
    est_verifiee: bool = False
    motif: Annotated[str, _texte(0, 300)] = ""


class ProduitEquipe(ProduitVendeur):
    boutique_nom: str
    cree_le: datetime


class Retrait(BaseModel):
    motif: Annotated[str, _texte(0, 300)] = ""  # vide : le produit revient en vente


class BilanBibou(BaseModel):
    en_vente: int
    ecartes: int
