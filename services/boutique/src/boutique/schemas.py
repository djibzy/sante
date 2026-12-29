from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from boutique.creations import MOTIF_MODELE
from boutique.paliers import Palier
from boutique.papeterie import TypeEnTete

CategorieReglementaire = Literal["libre", "pharmaceutique"]
MOTIF_SLUG = r"^[a-z0-9]+(-[a-z0-9]+)*$"


Metier = Literal[
    "infirmier", "sage-femme", "medecin", "pharmacie", "laboratoire", "dentiste",
    "aide-soignant", "etudiant",
]  # fmt: skip
Genre = Literal["femme", "homme", "mixte"]
Manches = Literal["courtes", "longues"]
Univers = Literal["tenues", "equipement", "campagnes", "papeterie"]
HEX = r"^#[0-9a-f]{6}$"
Disponibilite = Literal["en_stock", "peu", "epuise"]


class RayonPublic(BaseModel):
    id: UUID
    slug: str
    nom: str
    description: str
    univers: Univers
    nombre_produits: int


class MetierPublic(BaseModel):
    slug: Metier
    nom: str
    nombre_produits: int


class ConditionsVente(BaseModel):
    """Règles réglables de la boutique, citées par les conditions de vente."""

    acompte_pourcent: int = Field(description="Acompte des articles faits à la demande ; 0 : aucun")
    validite_devis_jours: int
    sms_actifs: bool = Field(
        description="Les SMS partent-ils vraiment ? Sinon la boutique ne les promet pas"
    )


class Couleur(BaseModel):
    nom: str
    hex: str | None


class Facette(BaseModel):
    valeur: str
    libelle: str
    nombre: int
    hex: str | None = None


class Facettes(BaseModel):
    """Valeurs possibles des filtres pour le rayon ou la recherche en cours, avec leur nombre
    de produits."""

    metiers: list[Facette] = []
    genres: list[Facette] = []
    couleurs: list[Facette] = []
    tailles: list[Facette] = []
    collections: list[Facette] = []


class ImagePublique(BaseModel):
    url: str
    texte_alternatif: str
    couleur: str | None = Field(None, description="Couleur de l'article sur la photo")


class FamilleCouleur(BaseModel):
    code: str
    nom: str
    hex: str
    nombre: int = Field(description="Articles de cette famille, avec les autres filtres")


class Tuile(BaseModel):
    """Un article dans une de ses couleurs : une case du mur de couleurs."""

    produit_slug: str
    nom: str
    rayon_slug: str
    genre: Genre | None
    couleur: str
    hex: str
    famille: str
    prix: int | None
    image: ImagePublique | None = Field(description="Photo de l'article dans cette couleur")
    distance: float | None = Field(None, description="Écart avec la couleur cherchée, 0 à 100")


class Exploration(BaseModel):
    familles: list[FamilleCouleur]
    tuiles: list[Tuile]


class VariantePublique(BaseModel):
    id: UUID
    sku: str
    libelle: str
    taille: str | None
    couleur: str | None
    couleur_hex: str | None
    prix: int | None = Field(description="Prix effectif en FCFA ; vide si vendu sur demande")
    disponibilite: Disponibilite | None = Field(
        None, description="Stock de l'article vendu tel quel ; vide si le stock n'est pas tenu"
    )
    restant: int | None = Field(None, description="Pièces restantes, quand il en reste peu")


class ProduitResume(BaseModel):
    id: UUID
    slug: str
    nom: str
    resume: str
    rayon_slug: str
    rayon_nom: str
    categorie_reglementaire: CategorieReglementaire
    vendable_en_ligne: bool
    personnalisable: bool
    prix_public: int | None
    prix_pro: int | None
    prix_avant_promo: int | None = Field(description="Prix barré pendant une promotion")
    promo_jusqu_au: date | None = Field(None, description="Dernier jour de la promotion")
    image: ImagePublique | None
    genre: Genre | None
    metiers: list[Metier]
    collection: str | None
    est_nouveau: bool
    couleurs: list[Couleur]
    tailles: list[str]
    delai_jours: int
    fabrique_sur_commande: bool = Field(description="Fabriqué ou brodé à l'atelier")
    note_moyenne: float | None = Field(None, description="Moyenne des avis publiés, sur 5")
    nombre_avis: int = 0
    est_essai: bool = Field(
        False, description="Produit d'essai, vu par le seul propriétaire en mode aperçu"
    )
    a_publier: bool = Field(False, description="Pas encore public, vu en mode aperçu seulement")
    prix_sur_demande: bool = Field(False, description="Sans prix : il se demande en devis")
    modeles_outil: list[str] = Field([], description="Modèles des outils de création")


class ProduitDetail(ProduitResume):
    description: str
    manches: Manches | None
    matiere: str
    entretien: str
    variantes: list[VariantePublique]
    images: list[ImagePublique]
    acompte_pourcent: int | None = Field(
        None, description="Acompte non remboursable des articles faits à la demande, en %"
    )
    acompte_toujours: bool = Field(
        False, description="Toujours fait à la demande ; sinon, seulement s'il est personnalisé"
    )
    paliers: list[Palier] = Field([], description="Prix dégressifs selon la quantité commandée")
    en_tete: TypeEnTete | None = Field(None, description="Papeterie : en-tête à saisir")
    feuillets_numerotes: int | None = Field(None, description="Numéros imprimés par pièce")
    disponibilite: Disponibilite | None = Field(
        None, description="Stock d'un article sans variante ; vide si le stock n'est pas tenu"
    )
    restant: int | None = Field(None, description="Pièces restantes, quand il en reste peu")


class RayonTrouve(BaseModel):
    slug: str
    nom: str


class Suggestions(BaseModel):
    """Réponses proposées pendant la saisie d'une recherche."""

    produits: list[ProduitResume]
    rayons: list[RayonTrouve]
    total: int = Field(description="Produits trouvés en tout pour ce texte")


class ArticleDeCreation(BaseModel):
    """L'article qui vend un modèle des outils, ou pourquoi il n'y en a pas."""

    produit: ProduitDetail | None
    motif: str | None = None


class PageProduits(BaseModel):
    elements: list[ProduitResume]
    total: int
    page: int
    par_page: int
    facettes: Facettes = Facettes()


ModeleOutil = Annotated[str, StringConstraints(pattern=MOTIF_MODELE, max_length=60)]


class CreationRayon(BaseModel):
    slug: str = Field(pattern=MOTIF_SLUG, max_length=80)
    nom: str = Field(min_length=2, max_length=120)
    description: str = ""
    univers: Univers = "tenues"
    position: int = 0


class ModificationRayon(BaseModel):
    nom: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = None
    position: int | None = None
    est_actif: bool | None = None
    univers: Univers | None = None


class CreationVariante(BaseModel):
    sku: str = Field(min_length=2, max_length=60)
    libelle: str = Field(min_length=1, max_length=120)
    taille: str | None = Field(default=None, max_length=20)
    couleur: str | None = Field(default=None, max_length=40)
    couleur_hex: str | None = Field(default=None, pattern=HEX)
    prix: int | None = Field(default=None, ge=0)
    position: int = 0


class CreationProduit(BaseModel):
    slug: str = Field(pattern=MOTIF_SLUG, max_length=120)
    nom: str = Field(min_length=2, max_length=200)
    resume: str = Field(default="", max_length=300)
    description: str = ""
    rayon_slug: str
    categorie_reglementaire: CategorieReglementaire = "libre"
    personnalisable: bool = False
    prix_public: int | None = Field(default=None, ge=0)
    prix_pro: int | None = Field(default=None, ge=0)
    prix_revient: int | None = Field(
        default=None,
        ge=0,
        le=100_000_000,
        description="Coût de la pièce, jamais public",
    )
    delai_jours: int = Field(default=7, ge=0, le=120)
    poste_atelier: str | None = Field(default=None, description="broderie, impression…")
    seuil_alerte: int = Field(default=0, ge=0)
    metiers: list[Metier] = []
    genre: Genre | None = None
    manches: Manches | None = None
    collection: str | None = Field(default=None, max_length=60)
    matiere: str = Field(default="", max_length=200)
    entretien: str = Field(default="", max_length=300)
    est_nouveau: bool = False
    prix_avant_promo: int | None = Field(default=None, ge=0, description="Prix barré")
    promo_jusqu_au: date | None = Field(None, description="Dernier jour du prix barré")
    paliers: list[Palier] = Field(default=[], description="Prix dégressifs selon la quantité")
    en_tete: TypeEnTete | None = Field(None, description="Papeterie : en-tête à saisir")
    feuillets_numerotes: int | None = Field(None, ge=1, le=10_000)
    prix_sur_demande: bool = Field(False, description="Sans prix : il se demande en devis")
    modeles_outil: list[ModeleOutil] = Field([], max_length=30)
    variantes: list[CreationVariante] = []


class ModificationProduit(BaseModel):
    nom: str | None = Field(default=None, min_length=2, max_length=200)
    resume: str | None = Field(default=None, max_length=300)
    description: str | None = None
    personnalisable: bool | None = None
    prix_public: int | None = Field(default=None, ge=0)
    prix_pro: int | None = Field(default=None, ge=0)
    prix_revient: int | None = Field(
        default=None,
        ge=0,
        le=100_000_000,
        description="Coût de la pièce, jamais public",
    )
    delai_jours: int | None = Field(default=None, ge=0, le=120)
    poste_atelier: str | None = None
    seuil_alerte: int | None = Field(default=None, ge=0)
    metiers: list[Metier] | None = None
    genre: Genre | None = None
    manches: Manches | None = None
    collection: str | None = Field(default=None, max_length=60)
    matiere: str | None = Field(default=None, max_length=200)
    entretien: str | None = Field(default=None, max_length=300)
    est_nouveau: bool | None = None
    prix_avant_promo: int | None = Field(default=None, ge=0)
    promo_jusqu_au: date | None = Field(None, description="Dernier jour du prix barré")
    paliers: list[Palier] | None = None
    en_tete: TypeEnTete | None = None
    feuillets_numerotes: int | None = Field(None, ge=1, le=10_000)
    prix_sur_demande: bool | None = None
    modeles_outil: list[ModeleOutil] | None = Field(None, max_length=30)
    verifie_par: str | None = Field(
        None, min_length=2, max_length=120, description="Qui a fait la vérification demandée"
    )
    est_actif: bool | None = None


class VarianteGestion(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sku: str
    libelle: str
    taille: str | None
    couleur: str | None
    couleur_hex: str | None
    prix: int | None
    position: int
    est_active: bool


class ProduitGestion(BaseModel):
    """Vue complète pour l'équipe : produits et variantes inactifs compris, prix réels."""

    id: UUID
    slug: str
    nom: str
    resume: str
    description: str
    rayon_slug: str
    rayon_nom: str
    categorie_reglementaire: CategorieReglementaire
    personnalisable: bool
    prix_public: int | None
    prix_pro: int | None
    prix_revient: int | None
    delai_jours: int
    poste_atelier: str | None
    seuil_alerte: int
    metiers: list[str]
    genre: str | None
    manches: str | None
    collection: str | None
    matiere: str
    entretien: str
    est_nouveau: bool
    prix_avant_promo: int | None
    promo_jusqu_au: date | None
    paliers: list[Palier]
    en_tete: TypeEnTete | None
    feuillets_numerotes: int | None
    est_actif: bool
    est_essai: bool = False
    a_publier: bool = False
    a_verifier: str | None = Field(None, description="À vérifier avant de mettre en ligne")
    verifie_par: str | None = None
    prix_sur_demande: bool = False
    modeles_outil: list[str] = []
    variantes: list[VarianteGestion]
    images: list[ImagePublique]


class RayonGestion(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    univers: str
    nom: str
    description: str
    position: int
    est_actif: bool


class ModificationVariante(BaseModel):
    libelle: str | None = Field(default=None, min_length=1, max_length=120)
    taille: str | None = Field(default=None, max_length=20)
    couleur: str | None = Field(default=None, max_length=40)
    couleur_hex: str | None = Field(default=None, pattern=HEX)
    prix: int | None = Field(default=None, ge=0)
    position: int | None = None
    est_active: bool | None = None


class NouvelleImage(BaseModel):
    url: str = Field(max_length=500, pattern=r"^(https://|/)[^\s<>\"']+$")
    texte_alternatif: str = Field(min_length=3, max_length=200)
    couleur: str | None = Field(None, max_length=40, description="Une couleur des variantes")


class ImagesProduit(BaseModel):
    images: list[NouvelleImage] = Field(max_length=8)
