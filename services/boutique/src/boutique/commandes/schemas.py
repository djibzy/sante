"""Échanges de l'API des commandes et des devis."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from boutique.broderie import Ecriture, Fil
from boutique.commandes.cadeau import CadeauDemande, CadeauVue
from boutique.commandes.cycle import ModeLivraison, ModePaiement, Moyen, Statut
from boutique.creations import Creation
from boutique.logos import MOTIF_JETON, Emplacement
from boutique.papeterie import NUMERO_MAX, EnTete

_CLE = r"^[A-Za-z0-9_-]+$"


class ZonePublique(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    nom: str
    frais: int
    delai_jours: int
    payee_d_avance: bool = Field(False, description="Hors de Bamako : le colis part une fois payé")
    precisions: str = Field("", description="Où et comment le colis arrive")


class ZoneGestion(ZonePublique):
    position: int
    est_active: bool


class CreationZone(BaseModel):
    slug: str = Field(min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    nom: str = Field(min_length=2, max_length=120)
    frais: int = Field(ge=0, le=1_000_000)
    delai_jours: int = Field(1, ge=0, le=60)
    payee_d_avance: bool = False
    precisions: str = Field("", max_length=200)
    position: int = 0


class ModificationZone(BaseModel):
    nom: str | None = Field(None, min_length=2, max_length=120)
    frais: int | None = Field(None, ge=0, le=1_000_000)
    delai_jours: int | None = Field(None, ge=0, le=60)
    payee_d_avance: bool | None = None
    precisions: str | None = Field(None, max_length=200)
    position: int | None = None
    est_active: bool | None = None


class LigneDemandee(BaseModel):
    produit_id: UUID
    variante_id: UUID | None = None
    quantite: int = Field(ge=1, le=500)
    personnalisation: str | None = Field(None, max_length=200, description="Texte à broder")
    fil: Fil | None = Field(None, description="Couleur du fil ; vide : l'atelier choisit")
    ecriture: Ecriture | None = Field(None, description="Écriture ; vide : l'atelier choisit")
    logo: str | None = Field(
        None, pattern=MOTIF_JETON, description="Jeton du logo envoyé (POST /api/v1/logos)"
    )
    emplacement_logo: Emplacement | None = None
    en_tete: EnTete | None = Field(None, description="Papeterie : en-tête à imprimer")
    numero_debut: int | None = Field(
        None, ge=1, le=NUMERO_MAX, description="Papeterie numérotée : premier numéro voulu"
    )
    creation: Creation | None = Field(None, description="Dessin fait dans un outil du site")
    sur_devis: bool = Field(False, description="Hors du catalogue : l'équipe donne le prix")


class Livraison(BaseModel):
    mode: ModeLivraison = ModeLivraison.RETRAIT
    zone_id: UUID | None = None
    adresse: str = Field("", max_length=300, description="Quartier, rue, porte, repère")


class DemandeChiffrage(BaseModel):
    lignes: list[LigneDemandee] = Field(min_length=1, max_length=50)
    livraison: Livraison = Livraison()
    code_promo: str | None = Field(None, max_length=30)
    carte_cadeau: str | None = Field(None, max_length=30, description="Code d'une carte cadeau")


class LigneChiffree(BaseModel):
    produit_id: UUID
    a_la_demande: bool = Field(description="Fait à la demande (brodé, imprimé, personnalisé)")
    variante_id: UUID | None
    produit_slug: str | None
    libelle: str
    sku: str | None
    quantite: int
    prix_unitaire: int | None
    montant: int
    personnalisation: str | None
    fil: Fil | None = None
    ecriture: Ecriture | None = None
    couleur: str | None = None
    couleur_hex: str | None = None
    genre: str | None = None
    image: str | None = Field(None, description="Photo de l'article dans la couleur choisie")
    logo: str | None = None
    emplacement_logo: str | None = None
    prix_logo: int | None = Field(
        None, description="Supplément du logo par pièce, compris dans le prix ; vide : à confirmer"
    )
    remise_quantite: int = Field(
        0, description="Remise du palier de quantité atteint, en %, comprise dans le prix"
    )
    en_tete: EnTete | None = None
    numero_debut: int | None = None
    numero_fin: int | None = None
    commandable: bool
    motif: str | None
    essai: bool = Field(False, description="Produit d'essai (mode aperçu du propriétaire)")
    creation: Creation | None = None
    a_chiffrer: bool = Field(False, description="Prix donné avant de commencer : devis seulement")


class Chiffrage(BaseModel):
    lignes: list[LigneChiffree]
    sous_total: int
    frais_livraison: int
    livraison_offerte_des: int | None = Field(
        None, description="Livraison offerte à partir de ce montant d'articles ; vide : jamais"
    )
    manque_livraison_offerte: int | None = Field(
        None, description="Montant d'articles qui manque pour la livraison offerte"
    )
    livraison_offerte: bool = Field(False, description="Frais de la zone offerts pour ce panier")
    remise: int = Field(0, description="Réduction du code promo, sur les articles")
    code_promo: str | None = Field(None, description="Code accepté (en majuscules)")
    libelle_promo: str | None = None
    code_refuse: str | None = Field(None, description="Pourquoi le code saisi ne s'applique pas")
    total: int
    carte_cadeau: int = Field(0, description="Part du total payée par la carte cadeau")
    carte_solde_apres: int | None = Field(None, description="Ce qui restera sur la carte")
    carte_refusee: str | None = Field(None, description="Pourquoi la carte saisie ne paie pas")
    acompte: int = Field(description="À régler une fois la commande confirmée (non remboursable)")
    date_estimee: date
    devis_possible: bool = Field(True, description="Tout peut partir en demande de devis")
    a_chiffrer: bool = Field(False, description="Un article au moins n'a pas encore de prix")
    commandable: bool
    essai: bool = Field(
        False,
        description="Panier d'essai (mode aperçu) : l'interface simule la commande, le "
        "serveur la refuserait",
    )


class Coordonnees(BaseModel):
    nom: str = Field(min_length=2, max_length=120)
    telephone: str = Field(min_length=6, max_length=30)


class CreationCommande(BaseModel):
    client: Coordonnees
    livraison: Livraison
    lignes: list[LigneDemandee] = Field(min_length=1, max_length=50)
    note: str = Field("", max_length=500)
    mode_paiement: ModePaiement = ModePaiement.A_LA_LIVRAISON
    code_promo: str | None = Field(None, max_length=30)
    carte_cadeau: str | None = Field(None, max_length=30, description="Code d'une carte cadeau")
    cadeau: CadeauDemande | None = Field(None, description="Commande offerte à quelqu'un")
    cle_suivi: str | None = Field(
        None,
        min_length=22,
        max_length=64,
        pattern=_CLE,
        description="Clé secrète tirée au hasard par l'appareil : sert de lien de suivi et "
        "évite un doublon si la commande est envoyée deux fois.",
    )


class CreationDevis(BaseModel):
    etablissement: str = Field(min_length=2, max_length=160)
    client: Coordonnees
    email: str | None = Field(None, max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    livraison: Livraison = Livraison()
    lignes: list[LigneDemandee] = Field(min_length=1, max_length=50)
    note: str = Field("", max_length=1000)
    cle_suivi: str | None = Field(None, min_length=22, max_length=64, pattern=_CLE)


class LigneVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    produit_id: UUID | None
    variante_id: UUID | None
    libelle: str
    sku: str | None
    quantite: int
    prix_unitaire: int
    montant: int
    personnalisation: str | None
    fil: Fil | None = None
    ecriture: Ecriture | None = None
    logo: str | None = Field(None, description="Logo du client à broder (lu par l'équipe)")
    emplacement_logo: str | None = None
    en_tete: EnTete | None = Field(None, description="Papeterie : en-tête imprimé")
    numero_debut: int | None = None
    numero_fin: int | None = None
    creation: Creation | None = Field(None, description="Dessin fait dans un outil du site")
    a_chiffrer: bool = Field(False, description="L'équipe doit encore donner son prix")


class EvenementVue(BaseModel):
    statut: Statut
    libelle: str
    note: str
    cree_le: datetime


class EpreuveVue(BaseModel):
    """Papeterie : l'épreuve de ce qui sera imprimé, et sa validation."""

    validee: bool = Field(description="Validée pour les articles tels qu'ils sont maintenant")
    validee_le: datetime | None = None
    par: str | None = Field(None, description="« client » ou « equipe »")
    peut_valider: bool = Field(description="Encore modifiable : la fabrication n'a pas commencé")


class CommandeClient(BaseModel):
    """Ce que voit le client sur son lien de suivi."""

    reference: str
    statut: Statut
    statut_libelle: str
    est_devis: bool
    cree_le: datetime
    nom_client: str
    telephone: str
    etablissement: str | None
    mode_livraison: ModeLivraison
    zone_nom: str | None
    zone_payee_d_avance: bool = Field(False, description="Le colis part une fois payé en entier")
    zone_precisions: str = ""
    adresse: str
    mode_paiement: ModePaiement
    lignes: list[LigneVue]
    sous_total: int
    frais_livraison: int
    remise: int
    total: int
    montant_paye: int
    reste_a_payer: int
    acompte: int = Field(description="Acompte des articles faits à la demande, non remboursable")
    acompte_restant: int = Field(description="Part de l'acompte encore à payer")
    acompte_garde: int = Field(description="Commande annulée par le client : acompte gardé")
    rembourse: int = Field(0, description="Déjà rendu au client (déduit du montant payé)")
    du_au_client: int = Field(0, description="Payé au-delà de ce que la boutique garde : à rendre")
    code_promo: str | None = Field(description="Code de réduction appliqué (montant : remise)")
    date_promise: date | None
    devis_valable_jusqu_au: date | None
    devis_disponible: bool
    facture: str | None
    livreur_nom: str | None
    livreur_telephone: str | None
    peut_annuler: bool
    peut_accepter: bool
    historique: list[EvenementVue]
    epreuve: EpreuveVue | None = Field(None, description="Papeterie à l'en-tête : son épreuve")
    cadeau: CadeauVue | None = Field(None, description="Commande offerte : à qui, et la carte")


class CommandeCreee(BaseModel):
    commande: CommandeClient
    cle_suivi: str


class CommandeResume(BaseModel):
    reference: str
    statut: Statut
    statut_libelle: str
    est_devis: bool
    cree_le: datetime
    nom_client: str
    telephone: str
    etablissement: str | None
    mode_livraison: ModeLivraison
    zone_nom: str | None
    total: int
    montant_paye: int
    du_au_client: int = Field(0, description="À rendre au client")
    nombre_articles: int
    date_promise: date | None
    messages_a_lire: int = Field(0, description="Messages de l'autre partie pas encore lus")


class PageCommandes(BaseModel):
    elements: list[CommandeResume]
    total: int
    page: int
    par_page: int


class EvenementGestion(EvenementVue):
    visible_client: bool
    acteur_id: UUID | None


class RemboursementVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    montant: int
    moyen: Moyen
    reference: str | None
    motif: str
    rembourse_par: UUID | None
    rembourse_le: datetime


class PaiementVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    montant: int
    moyen: Moyen
    reference: str | None
    encaisse_par: UUID | None
    encaisse_le: datetime


class Confiee(BaseModel):
    """Personne à qui la commande est confiée (partenaire ou membre de l'équipe)."""

    id: UUID
    nom: str
    libelle: str = Field(description="« Atelier de couture », « Atelier Bibou »…")


class OrdreAVerifier(BaseModel):
    prescripteur: str
    numero_ordre: str


class OrdreVerifie(BaseModel):
    saisi: str = Field(description="Le numéro tel que l'équipe l'a vérifié")
    source: str
    nom: str = Field(description="Qui l'a vérifié")
    le: datetime


class CommandeGestion(CommandeClient):
    """Vue complète pour l'équipe : notes internes, paiements, passages possibles."""

    id: UUID
    client_id: UUID | None
    email: str | None
    note_client: str
    tarif_professionnel: bool
    devis_emis_le: datetime | None
    paiements: list[PaiementVue]
    remboursements: list[RemboursementVue]
    historique_complet: list[EvenementGestion]
    passages_possibles: list[Statut]
    confiee_a: Confiee | None = None
    ordres_a_verifier: list[OrdreAVerifier] = Field(
        [], description="Ordonnanciers : numéros d'Ordre à vérifier avant la fabrication"
    )
    ordres_verifies: list[OrdreVerifie] = []


class VerificationOrdre(BaseModel):
    """Numéro d'inscription à l'Ordre vérifié par l'équipe avant d'imprimer un ordonnancier."""

    numero_ordre: str = Field(min_length=2, max_length=40)
    source: str = Field(
        min_length=3,
        max_length=200,
        description="Comment il a été vérifié : tableau de l'Ordre, carte professionnelle vue…",
    )


class ValidationEpreuve(BaseModel):
    """Épreuve validée par le client hors du site (téléphone, WhatsApp, à la boutique)."""

    note: str = Field(min_length=3, max_length=200, description="Comment le client l'a validée")


class ChangementStatut(BaseModel):
    statut: Statut
    note: str = Field("", max_length=500)
    visible_client: bool = True
    date_promise: date | None = None
    livreur_id: UUID | None = Field(None, description="Livreur, au départ en livraison")
    garder_acompte: bool = Field(
        True,
        description="Annulation demandée par le client : l'acompte payé reste acquis. Faux : "
        "annulation de la boutique, tout est rendu.",
    )


class LivreurVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nom: str
    telephone: str
    est_actif: bool


class CreationLivreur(BaseModel):
    nom: str = Field(min_length=2, max_length=120)
    telephone: str = Field(min_length=6, max_length=30)


class ModificationLivreur(BaseModel):
    nom: str | None = Field(None, min_length=2, max_length=120)
    telephone: str | None = Field(None, min_length=6, max_length=30)
    est_actif: bool | None = None


class ArretLivraison(BaseModel):
    """Une commande sur la feuille de route : où aller, qui appeler, combien encaisser."""

    reference: str
    statut: Statut
    client: str = Field(description="À qui remettre la commande")
    telephone: str
    offert_par: str | None = Field(None, description="Cadeau : l'acheteur ; vide sinon")
    telephone_acheteur: str | None = None
    zone_nom: str | None
    adresse: str
    reste_a_payer: int
    nombre_articles: int
    date_promise: date | None
    livreur_id: UUID | None
    livreur_nom: str | None


class MessageWhatsapp(BaseModel):
    """À ouvrir dans WhatsApp par l'équipe, qui le relit avant de l'envoyer."""

    numero: str = Field(description="Chiffres seuls, avec l'indicatif")
    texte: str


class NouveauPaiement(BaseModel):
    montant: int = Field(ge=1, le=100_000_000)
    moyen: Moyen
    reference: str | None = Field(None, max_length=80)

    @field_validator("moyen")
    @classmethod
    def _pas_en_ligne(cls, moyen: Moyen) -> Moyen:
        if moyen == Moyen.MOBILE_MONEY:
            raise ValueError("Réservé aux paiements faits en ligne par le client")
        if moyen == Moyen.CARTE_CADEAU:
            raise ValueError("Une carte cadeau s'encaisse avec son code")
        return moyen


class AutreCommande(BaseModel):
    reference: str
    cree_le: datetime
    statut: Statut
    statut_libelle: str
    total: int


class ClientDeLaCommande(BaseModel):
    """Le même numéro dans les autres commandes : l'équipe sait à qui elle parle."""

    autres_commandes: int
    remises: int
    annulees: int
    depense: int = Field(description="Total des commandes remises, FCFA")
    client_depuis: datetime | None
    dernieres: list[AutreCommande]


class LigneARecommander(BaseModel):
    """Ligne prête pour le panier de l'appareil (mêmes champs que lui)."""

    produit_id: UUID
    variante_id: UUID | None
    quantite: int
    personnalisation: str | None
    fil: Fil | None = None
    ecriture: Ecriture | None = None
    slug: str
    nom: str
    variante: str | None
    rayon_slug: str
    prix_indicatif: int | None
    creation: Creation | None = None
    en_tete: EnTete | None = Field(None, description="Papeterie : le même en-tête")
    numero_debut: int | None = Field(None, description="Papeterie : à la suite de la dernière")


class ARecommander(BaseModel):
    lignes: list[LigneARecommander]
    ecartes: list[str] = Field(description="Articles qui ne reviennent pas au panier, et pourquoi")


class NouveauRemboursement(BaseModel):
    montant: int = Field(ge=1, le=100_000_000)
    moyen: Moyen
    reference: str | None = Field(None, max_length=80)
    motif: str = Field("", max_length=200)
    prevenir_client: bool = Field(True, description="SMS au client : montant rendu")

    @field_validator("moyen")
    @classmethod
    def _pas_en_ligne(cls, moyen: Moyen) -> Moyen:
        if moyen == Moyen.MOBILE_MONEY:
            raise ValueError("Précisez l'opérateur (Orange Money, Moov Money) ou le moyen utilisé")
        return moyen


class LigneDevis(BaseModel):
    """Ligne d'un devis : produit du catalogue, ou ligne libre (forfait de broderie…)."""

    produit_id: UUID | None = None
    variante_id: UUID | None = None
    libelle: str | None = Field(None, min_length=2, max_length=250)
    quantite: int = Field(ge=1, le=10_000)
    prix_unitaire: int | None = Field(None, ge=0, le=100_000_000)
    personnalisation: str | None = Field(None, max_length=200)
    fil: Fil | None = None
    ecriture: Ecriture | None = None
    logo: str | None = Field(
        None, pattern=MOTIF_JETON, description="Logo déjà envoyé par le client pour cette commande"
    )
    emplacement_logo: Emplacement | None = None
    en_tete: EnTete | None = Field(
        None, description="Papeterie ; vide : celui de la commande pour ce produit, s'il y en a un"
    )
    numero_debut: int | None = Field(None, ge=1, le=NUMERO_MAX)
    ligne_id: UUID | None = Field(
        None, description="Ligne actuelle de la commande : sa création est gardée"
    )


class ModificationArticles(BaseModel):
    """Articles corrigés au téléphone avant la fabrication (taille, quantité, ajout, retrait).
    Prix vide : celui du catalogue ; une ligne déjà commandée garde le sien."""

    lignes: list[LigneDevis] = Field(min_length=1, max_length=80)
    note: str = Field("", max_length=500)
    prevenir_client: bool = Field(True, description="SMS au client : nouveau total et acompte")


class EmissionDevis(BaseModel):
    lignes: list[LigneDevis] = Field(min_length=1, max_length=80)
    remise: int = Field(0, ge=0)
    frais_livraison: int | None = Field(None, ge=0, le=1_000_000)
    validite_jours: int | None = Field(None, ge=1, le=120)
    note: str = Field("", max_length=500)
