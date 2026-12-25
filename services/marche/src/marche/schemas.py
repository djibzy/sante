from datetime import date, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from marche.models import ModeRemise, StatutBoutique, StatutCommande
from marche.referentiel import CATEGORIES, MOTIFS_SIGNALEMENT, MOYENS_PAIEMENT, TYPES_BOUTIQUE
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


class ZoneLivraison(BaseModel):
    nom: Annotated[str, _texte(2, 60)]
    prix: int = Field(ge=0, le=50_000)


class BoutiqueVue(_Lu):
    id: UUID
    slug: str
    nom: str
    type: str
    description: str
    quartier: str
    adresse: str
    horaires: str
    ouvre_a: str
    ferme_a: str
    jours_fermes: list[int]
    latitude: float | None
    longitude: float | None
    photo: str
    livre: bool
    retrait: bool
    frais_livraison: int
    zones_livraison: list[ZoneLivraison]
    delai_livraison: str
    est_verifiee: bool
    ouverte_maintenant: bool | None  # vide : heures inconnues
    note: float | None  # vide : pas encore assez d'avis
    notes_nombre: int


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
    # Rien n'a exactement ces mots : ce sont les noms les plus proches.
    approchant: bool = False
    medicament: bool = False  # la recherche nomme un médicament : le site dit où aller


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
    # Par boutique : un autre mode que celui du panier, et la zone de livraison choisie.
    modes: dict[UUID, ModeRemise] = Field(default={}, max_length=40)
    zones: dict[UUID, Annotated[str, _texte(0, 60)]] = Field(default={}, max_length=40)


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
    mode: ModeRemise
    zone: str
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
    id: UUID
    produit_id: UUID | None  # pour commander de nouveau
    cle_choix: str
    retiree: bool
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
    ouvre_a: str
    ferme_a: str
    jours_fermes: list[int]
    delai_livraison: str


class PartVue(_Lu):
    id: UUID
    statut: StatutCommande
    motif: str
    mode: ModeRemise
    zone: str
    note: int | None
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


class NoteDonnee(BaseModel):
    note: int = Field(ge=1, le=5)


class NouveauSignalement(BaseModel):
    motif: Annotated[str, _parmi(MOTIFS_SIGNALEMENT)]


# --- Vendeur ----------------------------------------------------------------------------------


Heure = Annotated[str, StringConstraints(pattern=r"^(([01]\d|2[0-3]):[0-5]\d)?$")]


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
    zones_livraison: list[ZoneLivraison] = Field(default=[], max_length=15)
    delai_livraison: Annotated[str, _texte(0, 40)] = ""
    ouvre_a: Heure = ""
    ferme_a: Heure = ""
    jours_fermes: list[Annotated[int, Field(ge=0, le=6)]] = Field(default=[], max_length=6)

    @model_validator(mode="after")
    def coherente(self) -> Self:
        if bool(self.ouvre_a) != bool(self.ferme_a):
            raise ValueError("Donnez l'heure d'ouverture et l'heure de fermeture")
        noms = [z.nom.lower() for z in self.zones_livraison]
        if len(set(noms)) != len(noms):
            raise ValueError("Deux zones de livraison ont le même nom")
        if not self.livre:
            self.zones_livraison = []
        if self.zones_livraison:
            self.frais_livraison = min(z.prix for z in self.zones_livraison)
        self.jours_fermes = sorted(set(self.jours_fermes))
        return self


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
    relecture: bool
    a_preparer: int = 0


class ChoixVendeur(Choix):
    stock: int | None = None


class SaisieChoix(BaseModel):
    """Une taille, une couleur. La clé est rendue telle quelle pour un choix déjà enregistré ;
    vide pour un nouveau."""

    cle: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{0,16}$")] = ""
    libelle: Annotated[str, _texte(1, 60)]
    prix: int = Field(ge=1, le=50_000_000)
    stock: int | None = Field(default=None, ge=0, le=1_000_000)


class SaisieProduit(BaseModel):
    nom: Annotated[str, _texte(2, 200)]
    description: Annotated[str, _texte(0, 2000)] = ""
    categorie: Categorie
    prix: int = Field(ge=1, le=50_000_000)
    stock: int | None = Field(default=None, ge=0, le=1_000_000)
    choix: list[SaisieChoix] = Field(default=[], max_length=30)
    est_visible: bool = True

    @field_validator("choix")
    @classmethod
    def sans_doublon(cls, choix: list[SaisieChoix]) -> list[SaisieChoix]:
        noms = [c.libelle.lower() for c in choix]
        cles = [c.cle for c in choix if c.cle]
        if len(set(noms)) != len(noms) or len(set(cles)) != len(cles):
            raise ValueError("Deux tailles ou couleurs ont le même nom")
        return choix


class ProduitVendeur(_Lu):
    id: UUID
    nom: str
    description: str
    categorie: str
    prix: int
    stock: int | None
    photo: str
    choix: list[ChoixVendeur]
    est_visible: bool
    est_disponible: bool
    motif_retrait: str
    est_relu: bool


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
    zone: str
    lignes: list[LigneVue]
    total_produits: int
    frais_livraison: int
    motif: str


class ChangementStatut(BaseModel):
    statut: Literal["prete", "en_livraison", "remise", "annulee"]
    motif: Annotated[str, _texte(0, 300)] = ""


class ProduitVendu(BaseModel):
    nom: str
    quantite: int
    montant: int


class Ventes(BaseModel):
    """Ce qui a été remis (donc encaissé), hors frais de livraison."""

    mois: str
    aujourdhui: int
    total: int
    commandes: int
    livraison: int
    annulees: int
    mois_precedent: int
    produits: list[ProduitVendu]


# --- Équipe -----------------------------------------------------------------------------------


class BoutiqueEquipe(BoutiqueVendeur):
    cree_le: datetime
    nombre_produits: int = 0
    rccm: str
    visitee_le: date | None
    controlee_par: str
    note_controle: str


class Controle(BaseModel):
    """Ce que l'équipe a vu en vérifiant la boutique."""

    rccm: Annotated[str, _texte(0, 60)] = ""
    visitee_le: date | None = None
    controlee_par: Annotated[str, _texte(0, 120)] = ""
    note_controle: Annotated[str, _texte(0, 500)] = ""
    relecture: bool = True


class DecisionBoutique(BaseModel):
    statut: Literal["ouverte", "suspendue", "refusee"]
    est_verifiee: bool = False
    motif: Annotated[str, _texte(0, 300)] = ""


class ProduitEquipe(ProduitVendeur):
    boutique_nom: str
    cree_le: datetime
    douteux: bool = False  # un dosage, une forme de médicament ou une promesse : à regarder
    signalements: dict[str, int] = {}  # motif : nombre, encore à traiter


class Retrait(BaseModel):
    motif: Annotated[str, _texte(0, 300)] = ""  # vide : le produit revient en vente


class BilanBibou(BaseModel):
    en_vente: int
    ecartes: int


class CommandeEquipe(BaseModel):
    reference: str
    cree_le: datetime
    nom: str
    telephone: str
    adresse: str
    paiement: str
    parts: list[PartVue]


class LigneTableau(BaseModel):
    boutique_id: UUID
    nom: str
    commandes: int
    en_cours: int
    remises: int
    annulees: int
    annulees_client: int  # comprises dans les précédentes
    montant: int  # remis, hors livraison
    note: float | None


class CommandeOubliee(BaseModel):
    reference: str
    boutique_nom: str
    boutique_telephone: str
    cree_le: datetime


class Tableau(BaseModel):
    jours: int
    commandes: int  # envois du client ; une commande peut avoir plusieurs boutiques
    boutiques: list[LigneTableau]
    oubliees: list[CommandeOubliee]
