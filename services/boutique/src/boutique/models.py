"""Catalogue (rayons, produits, variantes, images), zones de livraison, commandes et devis.

Règle réglementaire (décret n° 04-557) : chaque produit porte une catégorie. Les articles du
domaine pharmaceutique ne sont pas vendus en ligne par la boutique ; ils passent par le
pharmacien partenaire.

Montants en FCFA, en entiers. Une commande ne contient aucune donnée de santé.
"""

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    func,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from boutique.atelier.etats import EtatOrdre, MotifStock
from boutique.commandes.cycle import ModeLivraison, Moyen, Statut, valeurs_sql
from boutique.equipe.etats import Metier, RoleMembre, SensAvis
from boutique.messagerie.etats import Auteur, EtatProposition
from boutique.metiers import GENRES, MANCHES, UNIVERS
from boutique.papeterie import TypeEnTete
from socle.audit import JournalAuditMixin
from socle.db import CONVENTION_NOMMAGE, HorodatageMixin, IdMixin
from socle.limites import LimiteDebitMixin

CATEGORIE_LIBRE = "libre"
CATEGORIE_PHARMACEUTIQUE = "pharmaceutique"


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=CONVENTION_NOMMAGE)


def _valeurs(cles: dict[str, str]) -> str:
    return ", ".join(f"'{cle}'" for cle in cles)


class PosteAtelier(IdMixin, HorodatageMixin, Base):
    """Poste de l'atelier et sa capacité, qui sert à calculer les dates promises."""

    __tablename__ = "postes_atelier"
    __table_args__ = (CheckConstraint("capacite_jour > 0", name="capacite_positive"),)

    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    nom: Mapped[str] = mapped_column(String(80), nullable=False)
    capacite_jour: Mapped[int] = mapped_column(nullable=False)  # pièces par jour ouvré
    est_actif: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())


class Rayon(IdMixin, HorodatageMixin, Base):
    __tablename__ = "rayons"
    __table_args__ = (CheckConstraint(f"univers IN ({_valeurs(UNIVERS)})", name="univers_valide"),)

    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    # Famille du menu : tenues médicales, kits et matériel, campagnes.
    univers: Mapped[str] = mapped_column(
        String(20), nullable=False, default="tenues", server_default="tenues"
    )
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    position: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    est_actif: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())


class Produit(IdMixin, HorodatageMixin, Base):
    __tablename__ = "produits"
    __table_args__ = (
        CheckConstraint(
            f"categorie_reglementaire IN ('{CATEGORIE_LIBRE}', '{CATEGORIE_PHARMACEUTIQUE}')",
            name="categorie_valide",
        ),
        CheckConstraint(
            f"categorie_reglementaire <> '{CATEGORIE_LIBRE}' "
            "OR prix_public IS NOT NULL OR prix_sur_demande",
            name="prix_requis",
        ),
        CheckConstraint("NOT est_actif OR a_verifier IS NULL", name="verifie_avant_publication"),
        Index("ix_produits_modeles_outil", "modeles_outil", postgresql_using="gin"),
        CheckConstraint("prix_public IS NULL OR prix_public >= 0", name="prix_positif"),
        CheckConstraint("prix_revient IS NULL OR prix_revient >= 0", name="revient_positif"),
        CheckConstraint(
            "prix_avant_promo IS NULL OR prix_avant_promo > prix_public", name="promo_coherente"
        ),
        CheckConstraint(
            "promo_jusqu_au IS NULL OR prix_avant_promo IS NOT NULL", name="fin_de_promo_coherente"
        ),
        CheckConstraint(f"genre IS NULL OR genre IN ({_valeurs(GENRES)})", name="genre_valide"),
        CheckConstraint(
            f"manches IS NULL OR manches IN ({_valeurs(MANCHES)})", name="manches_valides"
        ),
        CheckConstraint(
            "nombre_avis >= 0 AND somme_notes BETWEEN nombre_avis AND 5 * nombre_avis",
            name="avis_coherents",
        ),
        Index("ix_produits_metiers", "metiers", postgresql_using="gin"),
        CheckConstraint(
            f"en_tete IS NULL OR en_tete IN ({valeurs_sql(TypeEnTete)})", name="en_tete_valide"
        ),
        CheckConstraint(
            "feuillets_numerotes IS NULL OR feuillets_numerotes BETWEEN 1 AND 10000",
            name="feuillets_valides",
        ),
    )

    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    nom: Mapped[str] = mapped_column(String(200), nullable=False)
    resume: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    rayon_id: Mapped[UUID] = mapped_column(ForeignKey("rayons.id"), index=True, nullable=False)
    categorie_reglementaire: Mapped[str] = mapped_column(
        String(20), nullable=False, default=CATEGORIE_LIBRE, server_default=CATEGORIE_LIBRE
    )
    personnalisable: Mapped[bool] = mapped_column(nullable=False, default=False)
    prix_public: Mapped[int | None] = mapped_column()  # en FCFA, hors taxes
    prix_pro: Mapped[int | None] = mapped_column()  # prix professionnel, si différent
    # Ce que la pièce coûte à la boutique (tissu, couture, broderie), pour suivre la marge :
    # lu par l'équipe seulement, jamais par le site public.
    prix_revient: Mapped[int | None] = mapped_column()
    delai_jours: Mapped[int] = mapped_column(nullable=False, default=7, server_default="7")
    est_actif: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())
    # Produit d'essai : vu par le seul propriétaire en mode aperçu, toujours inactif (donc
    # invisible du public, jamais commandable ni envoyé à l'atelier ou à l'imprimeur).
    est_essai: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false(), index=True
    )
    # Préparé par la boutique, pas encore en ligne : vu par le propriétaire en mode aperçu, où
    # sa commande est simulée. Il devient public quand on coche « En ligne ».
    a_publier: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    # Ce qu'il faut vérifier avant de le publier (contenu médical à relire…), puis qui l'a fait.
    a_verifier: Mapped[str | None] = mapped_column(String(200))
    verifie_par: Mapped[str | None] = mapped_column(String(120))
    # Sans prix public, l'article se demande en devis : « Prix donné avant de commencer ».
    prix_sur_demande: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    # Modèles des outils de création vendus par ce produit (boutique.creations).
    modeles_outil: Mapped[list[str]] = mapped_column(
        ARRAY(String(60)), nullable=False, default=list, server_default="{}"
    )
    # Poste de l'atelier qui fabrique l'article (broderie, impression, assemblage) ; vide pour
    # un article vendu tel quel, suivi en stock.
    poste_atelier: Mapped[str | None] = mapped_column(ForeignKey("postes_atelier.code"))
    seuil_alerte: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    # Prix dégressifs (papeterie surtout) : [{"a_partir_de": 10, "remise_pourcent": 8}, …],
    # seuils et remises croissants (boutique.paliers). La remise s'applique au prix de la pièce,
    # selon la quantité de ce produit dans la commande, toutes variantes confondues.
    paliers: Mapped[list[dict[str, int]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    # Papeterie (boutique.papeterie) : en-tête à imprimer (« structure », « prescripteur »), et
    # nombre de numéros par pièce pour un carnet numéroté (50 ordonnances, 50 bons…).
    en_tete: Mapped[str | None] = mapped_column(String(20))
    feuillets_numerotes: Mapped[int | None] = mapped_column()
    # Pour ranger et filtrer comme une boutique de tenues médicales : par métier, genre, manches.
    metiers: Mapped[list[str]] = mapped_column(
        ARRAY(String(30)), nullable=False, default=list, server_default="{}"
    )
    genre: Mapped[str | None] = mapped_column(String(10))
    manches: Mapped[str | None] = mapped_column(String(10))
    collection: Mapped[str | None] = mapped_column(String(60))
    matiere: Mapped[str] = mapped_column(String(200), nullable=False, default="", server_default="")
    entretien: Mapped[str] = mapped_column(
        String(300), nullable=False, default="", server_default=""
    )
    est_nouveau: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    prix_avant_promo: Mapped[int | None] = mapped_column()  # prix barré pendant une promotion
    # Dernier jour de la promotion (heure de Bamako) ; le lendemain, boutique.promotions.fin remet
    # le prix barré comme prix de vente. Vide : la promotion dure jusqu'à ce qu'on l'arrête.
    promo_jusqu_au: Mapped[date | None] = mapped_column(Date)
    # Avis publiés, recomptés à chaque décision de l'équipe : les listes affichent la note
    # sans calcul. Moyenne = somme_notes / nombre_avis.
    nombre_avis: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    somme_notes: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")

    rayon: Mapped[Rayon] = relationship(lazy="raise")
    variantes: Mapped[list["Variante"]] = relationship(
        back_populates="produit",
        cascade="all, delete-orphan",
        order_by="Variante.position",
        lazy="raise",
    )
    images: Mapped[list["ImageProduit"]] = relationship(
        cascade="all, delete-orphan", order_by="ImageProduit.position", lazy="raise"
    )

    @property
    def vendable_en_ligne(self) -> bool:
        return self.categorie_reglementaire == CATEGORIE_LIBRE


class Variante(IdMixin, Base):
    __tablename__ = "variantes"
    __table_args__ = (
        CheckConstraint("couleur_hex IS NULL OR couleur_hex ~ '^#[0-9a-f]{6}$'", name="hex_valide"),
    )

    produit_id: Mapped[UUID] = mapped_column(
        ForeignKey("produits.id", ondelete="CASCADE"), index=True, nullable=False
    )
    sku: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    couleur_hex: Mapped[str | None] = mapped_column(String(7))  # pastille, ex. #1f4fa8
    libelle: Mapped[str] = mapped_column(String(120), nullable=False)
    taille: Mapped[str | None] = mapped_column(String(20))
    couleur: Mapped[str | None] = mapped_column(String(40))
    prix: Mapped[int | None] = mapped_column()  # remplace le prix public du produit si renseigné
    position: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    est_active: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())

    produit: Mapped[Produit] = relationship(back_populates="variantes", lazy="raise")


class ImageProduit(IdMixin, Base):
    __tablename__ = "images_produits"

    produit_id: Mapped[UUID] = mapped_column(
        ForeignKey("produits.id", ondelete="CASCADE"), index=True, nullable=False
    )
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    texte_alternatif: Mapped[str] = mapped_column(String(200), nullable=False)
    position: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    # Couleur de l'article sur la photo (nom d'une couleur de ses variantes) : la photo suit
    # la couleur choisie sur la fiche, et illustre cette couleur sur la page « Explorer ».
    couleur: Mapped[str | None] = mapped_column(String(40))


class ZoneLivraison(IdMixin, HorodatageMixin, Base):
    __tablename__ = "zones_livraison"
    __table_args__ = (
        CheckConstraint("frais >= 0", name="frais_positifs"),
        CheckConstraint("delai_jours >= 0", name="delai_positif"),
    )

    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    frais: Mapped[int] = mapped_column(nullable=False)
    delai_jours: Mapped[int] = mapped_column(nullable=False, default=1, server_default="1")
    # Hors de Bamako, le colis voyage par une compagnie de transport : il part une fois payé en
    # entier, personne n'encaisse à l'arrivée.
    payee_d_avance: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    # Dit au client où et comment le colis arrive (« à retirer à la gare de Kayes »).
    precisions: Mapped[str] = mapped_column(
        String(200), nullable=False, default="", server_default=""
    )
    position: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    est_active: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())


def _maintenant() -> datetime:
    # Heure de l'application et non de la transaction : deux événements écrits dans la même
    # transaction gardent leur ordre.
    return datetime.now(UTC)


class Livreur(IdMixin, HorodatageMixin, Base):
    """Livreur de la boutique (salarié ou coursier à moto)."""

    __tablename__ = "livreurs"

    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    telephone: Mapped[str] = mapped_column(String(20), nullable=False)  # E.164
    est_actif: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())


class PosteEquipe(IdMixin, HorodatageMixin, Base):
    """Poste de l'équipe créé par la gestion (vendeuse, responsable des devis…) et les
    autorisations qu'il donne (``equipe.autorisations``)."""

    __tablename__ = "postes_equipe"

    nom: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(300))
    autorisations: Mapped[list[str]] = mapped_column(
        ARRAY(String(30)), nullable=False, default=list, server_default="{}"
    )


class MembreEquipe(IdMixin, HorodatageMixin, Base):
    """Personne de l'équipe ou partenaire (atelier de couture, imprimeur), ajoutée par la gestion.
    Ses droits sont un rôle de son compte (service Comptes) ; ici, ce que la boutique en sait."""

    __tablename__ = "membres_equipe"
    __table_args__ = (
        CheckConstraint(f"role IN ({valeurs_sql(RoleMembre)})", name="role_valide"),
        CheckConstraint(
            f"metier IS NULL OR metier IN ({valeurs_sql(Metier)})", name="metier_valide"
        ),
    )

    compte_id: Mapped[UUID] = mapped_column(unique=True, nullable=False)  # compte (Comptes)
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    telephone: Mapped[str] = mapped_column(String(20), nullable=False)  # E.164
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    metier: Mapped[str | None] = mapped_column(String(20))
    est_actif: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())
    # Pour la gestion : vide, tous les droits ; sinon, ceux du poste.
    poste_id: Mapped[UUID | None] = mapped_column(ForeignKey("postes_equipe.id"), index=True)

    poste: Mapped[PosteEquipe | None] = relationship(lazy="raise")


class PrixLogo(Base):
    """Prix d'un logo du client brodé ou imprimé, par pièce et par emplacement (FCFA), réglé
    par la gestion. Vide : le prix est confirmé au téléphone, rien n'est ajouté en ligne."""

    __tablename__ = "prix_logos"
    __table_args__ = (CheckConstraint("prix IS NULL OR prix >= 0", name="prix_positif"),)

    emplacement: Mapped[str] = mapped_column(String(20), primary_key=True)
    prix: Mapped[int | None] = mapped_column()
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class ReglageBoutique(Base):
    """Réglage de la boutique changé par le propriétaire depuis la gestion (numéro WhatsApp…).
    Absent ou vide : l'interface garde la valeur de sa configuration."""

    __tablename__ = "reglages_boutique"

    cle: Mapped[str] = mapped_column(String(40), primary_key=True)
    valeur: Mapped[str | None] = mapped_column(String(200))
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Commande(IdMixin, HorodatageMixin, Base):
    """Commande d'un client, ou devis demandé par une structure qui devient commande s'il est
    accepté. Le numéro (référence BB-1001) est attribué par la base."""

    __tablename__ = "commandes"
    __table_args__ = (
        CheckConstraint(f"statut IN ({valeurs_sql(Statut)})", name="statut_valide"),
        CheckConstraint(
            f"mode_livraison IN ({valeurs_sql(ModeLivraison)})", name="mode_livraison_valide"
        ),
        CheckConstraint(
            f"mode_livraison = '{ModeLivraison.RETRAIT}' OR zone_id IS NOT NULL",
            name="zone_requise",
        ),
        CheckConstraint(
            "sous_total >= 0 AND frais_livraison >= 0 AND remise >= 0 AND montant_paye >= 0",
            name="montants_positifs",
        ),
        CheckConstraint("total = sous_total + frais_livraison - remise", name="total_coherent"),
        CheckConstraint("total >= 0", name="total_positif"),
        CheckConstraint("acompte >= 0 AND acompte <= total", name="acompte_valide"),
        CheckConstraint(
            "acompte_garde >= 0 AND acompte_garde <= acompte", name="acompte_garde_valide"
        ),
    )

    numero: Mapped[int] = mapped_column(Integer, Identity(start=1001), unique=True, nullable=False)
    statut: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    client_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)  # compte unique, si connecté
    nom_client: Mapped[str] = mapped_column(String(120), nullable=False)
    telephone: Mapped[str] = mapped_column(String(20), index=True, nullable=False)  # E.164
    email: Mapped[str | None] = mapped_column(String(200))
    etablissement: Mapped[str | None] = mapped_column(String(160))
    mode_livraison: Mapped[str] = mapped_column(String(20), nullable=False)
    zone_id: Mapped[UUID | None] = mapped_column(ForeignKey("zones_livraison.id"))
    adresse: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")
    note_client: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    mode_paiement: Mapped[str] = mapped_column(String(30), nullable=False)
    sous_total: Mapped[int] = mapped_column(nullable=False)
    frais_livraison: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    remise: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    total: Mapped[int] = mapped_column(nullable=False)
    montant_paye: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    # Acompte des articles faits à la demande, fixé à la commande (ou au devis) : il lance la
    # fabrication et reste acquis si le client annule ensuite.
    acompte: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    # Part de l'acompte gardée quand le client annule (non remboursable) ; le reste lui est rendu.
    acompte_garde: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    date_promise: Mapped[date | None] = mapped_column(Date)
    devis_emis_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    devis_valable_jusqu_au: Mapped[date | None] = mapped_column(Date)
    # Depuis quand la commande est dans son statut, et combien de rappels SMS ont suivi (remis à
    # zéro à chaque changement de statut) : acompte attendu, devis bientôt expiré.
    statut_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_maintenant, server_default=func.now()
    )
    relances: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    # Code de réduction appliqué à la commande (la remise est dans « remise »).
    code_promo: Mapped[str | None] = mapped_column(String(30), index=True)
    # Prix professionnels accordés à la commande (soignant vérifié) : une correction des
    # articles par l'équipe reprend le même tarif.
    tarif_professionnel: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    # Empreinte SHA-256 de la clé du lien de suivi ; la clé elle-même n'est jamais stockée.
    empreinte_cle_suivi: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    # Numéros d'inscription à l'Ordre vérifiés par l'équipe avant d'imprimer des ordonnanciers
    # (boutique.papeterie) : [{"numero": "ML1234", "saisi": "ML 1234", "par": "…", "nom": "…",
    # "le": "2026-12-07T…", "source": "Tableau de l'Ordre"}].
    ordres_verifies: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    # Épreuve de la papeterie validée (boutique.papeterie) : {"empreinte": …, "le": …,
    # "par": "client" | "equipe", "nom": …, "note": …}. Elle ne vaut que pour les lignes dont
    # elle porte l'empreinte.
    epreuve_validee: Mapped[dict[str, str] | None] = mapped_column(JSONB)
    # Commande offerte (boutique.commandes.cadeau) : {"destinataire": …, "telephone": E.164 ou
    # null, "carte": …, "message": …, "signature": …} ; vide : achat pour soi.
    cadeau: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # Lien « payer pour un proche » : ne permet que de voir le montant dû et de payer en ligne.
    # Liens de suivi envoyés par l'équipe (« Prévenir sur WhatsApp ») : empreintes de leurs clés,
    # en plus de celle du client ; les dernières seulement (boutique.commandes.whatsapp).
    empreintes_partage: Mapped[list[str]] = mapped_column(
        ARRAY(String(64)), nullable=False, default=list, server_default="{}"
    )
    empreinte_cle_paiement: Mapped[str | None] = mapped_column(String(64), unique=True)
    livreur_id: Mapped[UUID | None] = mapped_column(ForeignKey("livreurs.id"), index=True)
    # Personne (partenaire ou membre de l'équipe) à qui la commande est confiée.
    confiee_a_id: Mapped[UUID | None] = mapped_column(ForeignKey("membres_equipe.id"), index=True)

    zone: Mapped[ZoneLivraison | None] = relationship(lazy="raise")
    livreur: Mapped["Livreur | None"] = relationship(lazy="raise")
    confiee_a: Mapped[MembreEquipe | None] = relationship(lazy="raise")
    facture: Mapped["Facture | None"] = relationship(lazy="raise", back_populates="commande")
    lignes: Mapped[list["LigneCommande"]] = relationship(
        back_populates="commande",
        cascade="all, delete-orphan",
        order_by="LigneCommande.position",
        lazy="raise",
    )
    evenements: Mapped[list["EvenementCommande"]] = relationship(
        cascade="all, delete-orphan", order_by="EvenementCommande.cree_le", lazy="raise"
    )
    paiements: Mapped[list["Paiement"]] = relationship(
        order_by="Paiement.encaisse_le", lazy="raise"
    )
    remboursements: Mapped[list["Remboursement"]] = relationship(
        order_by="Remboursement.rembourse_le", lazy="raise"
    )

    @property
    def reference(self) -> str:
        return f"BB-{self.numero}"

    @property
    def reste_a_payer(self) -> int:
        """Rien pour une commande annulée ou un devis refusé : le client ne doit plus rien."""
        if self.statut in (Statut.ANNULEE, Statut.DEVIS_REFUSE):
            return 0
        return max(self.total - self.montant_paye, 0)


class LigneCommande(IdMixin, Base):
    """Ligne figée au moment de la commande (libellé et prix), ou ligne libre d'un devis
    (forfait de broderie d'un logo, par exemple) sans produit associé."""

    __tablename__ = "lignes_commande"
    __table_args__ = (
        CheckConstraint("quantite > 0", name="quantite_positive"),
        CheckConstraint("prix_unitaire >= 0", name="prix_positif"),
        CheckConstraint("montant = quantite * prix_unitaire", name="montant_coherent"),
    )

    commande_id: Mapped[UUID] = mapped_column(
        ForeignKey("commandes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    produit_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("produits.id", ondelete="SET NULL"), index=True
    )
    variante_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("variantes.id", ondelete="SET NULL")
    )
    libelle: Mapped[str] = mapped_column(String(250), nullable=False)
    sku: Mapped[str | None] = mapped_column(String(60))
    quantite: Mapped[int] = mapped_column(nullable=False)
    prix_unitaire: Mapped[int] = mapped_column(nullable=False)
    montant: Mapped[int] = mapped_column(nullable=False)
    # Prix de revient de la pièce le jour de la commande ; vide : pas encore renseigné.
    cout_unitaire: Mapped[int | None] = mapped_column()
    personnalisation: Mapped[str | None] = mapped_column(String(200))  # texte à broder
    fil: Mapped[str | None] = mapped_column(String(20))  # couleur du fil (boutique.broderie)
    ecriture: Mapped[str | None] = mapped_column(String(20))  # écriture brodée
    # Logo du client à broder ou imprimer (boutique.logos) : nom du fichier privé, emplacement.
    logo: Mapped[str | None] = mapped_column(String(60))
    emplacement_logo: Mapped[str | None] = mapped_column(String(20))
    # Papeterie (boutique.papeterie) : en-tête imprimé, tel que saisi, et plage de numéros.
    en_tete: Mapped[dict[str, str | None] | None] = mapped_column(JSONB)
    numero_debut: Mapped[int | None] = mapped_column()
    numero_fin: Mapped[int | None] = mapped_column()
    # Dessin fait dans un outil du site (boutique.creations), pour le refaire à l'identique.
    creation: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # Devis demandé sans prix de catalogue : l'équipe doit donner le prix de cette ligne.
    a_chiffrer: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    position: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")

    commande: Mapped[Commande] = relationship(back_populates="lignes", lazy="raise")


class EvenementCommande(IdMixin, Base):
    """Historique daté : chaque changement de statut, avec une note éventuelle."""

    __tablename__ = "evenements_commande"

    commande_id: Mapped[UUID] = mapped_column(
        ForeignKey("commandes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    statut: Mapped[str] = mapped_column(String(20), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    visible_client: Mapped[bool] = mapped_column(nullable=False, default=True)
    acteur_id: Mapped[UUID | None] = mapped_column(Uuid)
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_maintenant
    )


class AvisEquipe(IdMixin, HorodatageMixin, Base):
    """Avis d'une personne de l'équipe sur une commande ou un devis, pour décider ensemble.
    Interne : le client ne le voit jamais. Un avis par personne et par commande, qu'elle peut
    changer."""

    __tablename__ = "avis_equipe"
    __table_args__ = (
        CheckConstraint(f"sens IN ({valeurs_sql(SensAvis)})", name="sens_valide"),
        UniqueConstraint("commande_id", "auteur_id", name="un_avis_par_personne"),
    )

    commande_id: Mapped[UUID] = mapped_column(
        ForeignKey("commandes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    auteur_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)  # compte (Comptes)
    auteur_nom: Mapped[str] = mapped_column(String(120), nullable=False)
    sens: Mapped[str] = mapped_column(String(20), nullable=False)
    commentaire: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")


class Paiement(IdMixin, Base):
    """Encaissement enregistré par l'équipe (paiement à la livraison, acompte d'un devis)."""

    __tablename__ = "paiements"
    __table_args__ = (
        CheckConstraint("montant > 0", name="montant_positif"),
        CheckConstraint(f"moyen IN ({valeurs_sql(Moyen)})", name="moyen_valide"),
    )

    commande_id: Mapped[UUID] = mapped_column(
        ForeignKey("commandes.id"), index=True, nullable=False
    )
    montant: Mapped[int] = mapped_column(nullable=False)
    moyen: Mapped[str] = mapped_column(String(20), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(80))  # n° de transaction, de chèque…
    encaisse_par: Mapped[UUID | None] = mapped_column(Uuid)
    encaisse_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_maintenant
    )


class Remboursement(IdMixin, Base):
    """Argent rendu au client : trop-perçu, annulation par la boutique, part de l'acompte au-delà
    de ce qui est gardé. Le montant payé de la commande baisse d'autant ; la ligne reste pour
    la comptabilité (sortie de caisse)."""

    __tablename__ = "remboursements"
    __table_args__ = (
        CheckConstraint("montant > 0", name="montant_positif"),
        CheckConstraint(f"moyen IN ({valeurs_sql(Moyen)})", name="moyen_valide"),
    )

    commande_id: Mapped[UUID] = mapped_column(
        ForeignKey("commandes.id"), index=True, nullable=False
    )
    montant: Mapped[int] = mapped_column(nullable=False)
    moyen: Mapped[str] = mapped_column(String(20), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(80))  # n° de transaction, de chèque…
    motif: Mapped[str] = mapped_column(String(200), nullable=False, default="", server_default="")
    rembourse_par: Mapped[UUID | None] = mapped_column(Uuid)
    rembourse_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_maintenant
    )


class OrdreFabrication(IdMixin, HorodatageMixin, Base):
    """Une ligne de commande à fabriquer, créée quand la commande est confirmée."""

    __tablename__ = "ordres_fabrication"
    __table_args__ = (
        CheckConstraint(f"etat IN ({valeurs_sql(EtatOrdre)})", name="etat_valide"),
        CheckConstraint("quantite > 0", name="quantite_positive"),
    )

    commande_id: Mapped[UUID] = mapped_column(
        ForeignKey("commandes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ligne_id: Mapped[UUID] = mapped_column(
        ForeignKey("lignes_commande.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    poste: Mapped[str] = mapped_column(ForeignKey("postes_atelier.code"), nullable=False)
    libelle: Mapped[str] = mapped_column(String(250), nullable=False)
    personnalisation: Mapped[str | None] = mapped_column(String(200))
    fil: Mapped[str | None] = mapped_column(String(20))  # couleur du fil (boutique.broderie)
    ecriture: Mapped[str | None] = mapped_column(String(20))  # écriture brodée
    logo: Mapped[str | None] = mapped_column(String(60))
    emplacement_logo: Mapped[str | None] = mapped_column(String(20))
    quantite: Mapped[int] = mapped_column(nullable=False)
    etat: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    date_promise: Mapped[date | None] = mapped_column(Date)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    commence_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    termine_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    commande: Mapped[Commande] = relationship(lazy="raise")


class MouvementStock(IdMixin, Base):
    """Journal du stock : le niveau d'un article est la somme de ses mouvements."""

    __tablename__ = "mouvements_stock"
    __table_args__ = (
        CheckConstraint(f"motif IN ({valeurs_sql(MotifStock)})", name="motif_valide"),
        CheckConstraint("quantite <> 0", name="quantite_non_nulle"),
    )

    produit_id: Mapped[UUID] = mapped_column(ForeignKey("produits.id"), index=True, nullable=False)
    variante_id: Mapped[UUID | None] = mapped_column(ForeignKey("variantes.id"), index=True)
    quantite: Mapped[int] = mapped_column(nullable=False)  # positive en entrée, négative en sortie
    motif: Mapped[str] = mapped_column(String(20), nullable=False)
    commande_id: Mapped[UUID | None] = mapped_column(ForeignKey("commandes.id"), index=True)
    # Vendu sur le marché : la référence de la commande passée là-bas (boutique.routes.interne).
    vente_marche: Mapped[str | None] = mapped_column(String(20), index=True)
    note: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")
    acteur_id: Mapped[UUID | None] = mapped_column(Uuid)
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_maintenant
    )


class CompteurFactures(Base):
    """Dernier numéro de facture attribué, par année : verrouillé à chaque facture, il donne
    une numérotation continue, sans trou ni doublon."""

    __tablename__ = "compteurs_factures"

    annee: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    dernier: Mapped[int] = mapped_column(nullable=False, default=0)


class Facture(IdMixin, Base):
    """Facture d'une commande, émise à la livraison (ou plus tôt, à la demande d'une structure).
    Les lignes et les montants sont ceux de la commande, figés depuis sa confirmation."""

    __tablename__ = "factures"
    __table_args__ = (UniqueConstraint("annee", "numero"),)

    commande_id: Mapped[UUID] = mapped_column(
        ForeignKey("commandes.id"), unique=True, nullable=False
    )
    annee: Mapped[int] = mapped_column(nullable=False)
    numero: Mapped[int] = mapped_column(nullable=False)
    montant: Mapped[int] = mapped_column(nullable=False)
    emise_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_maintenant
    )
    emise_par: Mapped[UUID | None] = mapped_column(Uuid)

    commande: Mapped[Commande] = relationship(back_populates="facture", lazy="raise")

    @property
    def reference(self) -> str:
        return f"F{self.annee}-{self.numero:05d}"


class Notification(IdMixin, Base):
    """SMS à envoyer au client (boîte d'envoi) ; jamais de donnée de santé dans le texte."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("etat IN ('a_envoyer', 'envoyee', 'echec')", name="etat_valide"),
        CheckConstraint("canal IN ('sms')", name="canal_valide"),
    )

    commande_id: Mapped[UUID | None] = mapped_column(ForeignKey("commandes.id"), index=True)
    canal: Mapped[str] = mapped_column(String(10), nullable=False)
    destinataire: Mapped[str] = mapped_column(String(20), nullable=False)  # E.164
    message: Mapped[str] = mapped_column(Text, nullable=False)
    etat: Mapped[str] = mapped_column(String(10), index=True, nullable=False)
    tentatives: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    derniere_erreur: Mapped[str | None] = mapped_column(String(500))
    identifiant_fournisseur: Mapped[str | None] = mapped_column(String(200))
    prochain_essai: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_maintenant
    )
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_maintenant
    )
    envoyee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TransactionPaiement(IdMixin, HorodatageMixin, Base):
    """Paiement en ligne demandé à l'agrégateur (CinetPay). Son statut ne vient jamais de la
    notification reçue : il est toujours relu auprès de l'agrégateur."""

    __tablename__ = "transactions_paiement"
    __table_args__ = (
        CheckConstraint(
            "statut IN ('initiee', 'acceptee', 'refusee', 'anomalie')", name="statut_valide"
        ),
        CheckConstraint("montant > 0", name="montant_positif"),
    )

    commande_id: Mapped[UUID] = mapped_column(
        ForeignKey("commandes.id"), index=True, nullable=False
    )
    fournisseur: Mapped[str] = mapped_column(String(20), nullable=False)
    transaction_id: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    montant: Mapped[int] = mapped_column(nullable=False)
    statut: Mapped[str] = mapped_column(String(10), index=True, nullable=False)
    adresse_paiement: Mapped[str | None] = mapped_column(String(500))
    operateur: Mapped[str | None] = mapped_column(String(20))  # OM, MOOV…
    reference_operateur: Mapped[str | None] = mapped_column(String(80))
    paiement_id: Mapped[UUID | None] = mapped_column(ForeignKey("paiements.id"))


class Avis(IdMixin, HorodatageMixin, Base):
    """Avis d'un client sur un produit qu'il a reçu : un par produit et par commande, publié
    seulement après relecture par l'équipe (aucune information médicale, aucun nom complet)."""

    __tablename__ = "avis"
    __table_args__ = (
        CheckConstraint("note BETWEEN 1 AND 5", name="note_valide"),
        CheckConstraint("statut IN ('en_attente', 'publie', 'refuse')", name="statut_valide"),
        CheckConstraint("statut <> 'refuse' OR motif_refus IS NOT NULL", name="motif_requis"),
        UniqueConstraint("commande_id", "produit_id"),
    )

    produit_id: Mapped[UUID] = mapped_column(ForeignKey("produits.id"), index=True, nullable=False)
    commande_id: Mapped[UUID] = mapped_column(ForeignKey("commandes.id"), nullable=False)
    note: Mapped[int] = mapped_column(nullable=False)
    texte: Mapped[str] = mapped_column(String(1000), nullable=False)
    auteur: Mapped[str] = mapped_column(String(60), nullable=False)  # « Aminata T. »
    statut: Mapped[str] = mapped_column(
        String(10), index=True, nullable=False, default="en_attente"
    )
    motif_refus: Mapped[str | None] = mapped_column(String(200))  # montré au client
    reponse: Mapped[str | None] = mapped_column(String(1000))  # de la boutique, publiée avec
    modere_par: Mapped[UUID | None] = mapped_column(Uuid)
    modere_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CodePromo(IdMixin, HorodatageMixin, Base):
    """Code de réduction saisi au panier : un pourcentage ou un montant en FCFA sur les articles
    (jamais sur la livraison), valable sur une période, avec un minimum d'achat, un nombre
    d'utilisations et, s'il le faut, une seule utilisation par numéro de téléphone. Les
    utilisations se comptent sur les commandes non annulées qui le portent."""

    __tablename__ = "codes_promo"
    __table_args__ = (
        CheckConstraint("nature IN ('pourcentage', 'montant')", name="nature_valide"),
        CheckConstraint(
            "valeur > 0 AND (nature <> 'pourcentage' OR valeur <= 90)", name="valeur_valide"
        ),
        CheckConstraint("minimum >= 0", name="minimum_positif"),
        CheckConstraint(
            "utilisations_max IS NULL OR utilisations_max > 0", name="utilisations_valides"
        ),
        CheckConstraint("fin IS NULL OR fin >= debut", name="periode_valide"),
        CheckConstraint("code = upper(code)", name="code_majuscules"),
        CheckConstraint("origine IN ('equipe', 'parrainage', 'recompense')", name="origine_valide"),
    )

    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    libelle: Mapped[str] = mapped_column(String(120), nullable=False)
    nature: Mapped[str] = mapped_column(String(12), nullable=False)
    valeur: Mapped[int] = mapped_column(nullable=False)  # % (au plus 90) ou FCFA
    minimum: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    debut: Mapped[date] = mapped_column(Date, nullable=False)
    fin: Mapped[date | None] = mapped_column(Date)
    utilisations_max: Mapped[int | None] = mapped_column()
    une_fois_par_client: Mapped[bool] = mapped_column(
        nullable=False, default=True, server_default=true()
    )
    est_actif: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())
    # « equipe » : créé dans la gestion. « parrainage » : le code personnel d'une cliente, pour la
    # première commande d'une collègue. « recompense » : son remerciement, qu'elle seule utilise
    # (boutique.promotions.parrainage).
    origine: Mapped[str] = mapped_column(
        String(12), nullable=False, default="equipe", server_default="equipe"
    )
    # Parrainage : la personne à qui est le code (compte et téléphone E.164).
    client_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)
    telephone: Mapped[str | None] = mapped_column(String(20))
    # Récompense : la commande qui l'a fait gagner, une seule fois.
    filleul_commande_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("commandes.id", ondelete="SET NULL"), unique=True
    )


class CarteCadeau(IdMixin, HorodatageMixin, Base):
    """Carte cadeau d'un montant libre, vendue par l'équipe une fois payée. Son code se saisit au
    moment de commander ; ce qui n'est pas dépensé reste sur la carte. L'argent entre en caisse à
    la vente : payer avec la carte n'est pas un nouvel encaissement."""

    __tablename__ = "cartes_cadeaux"
    __table_args__ = (
        CheckConstraint("montant > 0", name="montant_positif"),
        CheckConstraint("solde >= 0 AND solde <= montant", name="solde_valide"),
        CheckConstraint(f"moyen IN ({valeurs_sql(Moyen)})", name="moyen_valide"),
        CheckConstraint("code = upper(code)", name="code_majuscules"),
    )

    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    montant: Mapped[int] = mapped_column(nullable=False)
    solde: Mapped[int] = mapped_column(nullable=False)
    acheteur: Mapped[str] = mapped_column(String(120), nullable=False)
    beneficiaire: Mapped[str] = mapped_column(
        String(120), nullable=False, default="", server_default=""
    )
    moyen: Mapped[str] = mapped_column(String(20), nullable=False)  # comment elle a été payée
    reference: Mapped[str | None] = mapped_column(String(80))
    expire_le: Mapped[date | None] = mapped_column(Date)
    est_active: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())
    vendue_par: Mapped[UUID | None] = mapped_column(Uuid)


class Favori(Base):
    """Article gardé en favori par un compte : il le retrouve sur un autre téléphone."""

    __tablename__ = "favoris"

    client_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    produit_id: Mapped[UUID] = mapped_column(
        ForeignKey("produits.id", ondelete="CASCADE"), primary_key=True
    )
    rang: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")


class QuestionBoutique(IdMixin, HorodatageMixin, Base):
    """Question fréquente écrite ou corrigée par l'équipe. Avec une clé, elle remplace la question
    livrée avec le site (ou la cache) ; sans clé, elle s'ajoute aux autres."""

    __tablename__ = "questions_boutique"

    cle: Mapped[str | None] = mapped_column(String(60), unique=True)
    groupe: Mapped[str] = mapped_column(String(60), nullable=False)
    question: Mapped[str] = mapped_column(String(200), nullable=False)
    reponse: Mapped[str] = mapped_column(Text, nullable=False)
    position: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    est_visible: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())


class CoffretBoutique(IdMixin, HorodatageMixin, Base):
    """Coffret de l'espace « Offrir ». Avec une clé, il remplace le coffret livré avec le site (ou
    le cache) ; sans clé, il s'ajoute. Son prix reste la somme des prix de ses articles."""

    __tablename__ = "coffrets_boutique"

    cle: Mapped[str | None] = mapped_column(String(60), unique=True)
    nom: Mapped[str] = mapped_column(String(80), nullable=False)
    texte: Mapped[str] = mapped_column(String(200), nullable=False)
    teinte: Mapped[str] = mapped_column(String(20), nullable=False)
    articles: Mapped[list[str]] = mapped_column(ARRAY(String(120)), nullable=False)  # slugs
    position: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    est_visible: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())


class VisitesJour(Base):
    """Visites du site additionnées par jour et par page : des nombres, rien sur personne (ni
    adresse IP, ni appareil, ni compte). Voir boutique.frequentation."""

    __tablename__ = "visites_jour"

    jour: Mapped[date] = mapped_column(Date, primary_key=True)
    page: Mapped[str] = mapped_column(String(140), primary_key=True)
    vues: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    sorties: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")


class TenueProposee(IdMixin, HorodatageMixin, Base):
    """Tenue composée par l'équipe dans « Composer ma tenue » et proposée aux clients (« la
    tenue du bloc », « la tenue de la maternité ») : une pièce par place, chacune dans sa
    couleur. Les pièces devenues indisponibles sont ignorées à l'affichage."""

    __tablename__ = "tenues_proposees"

    nom: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(
        String(300), nullable=False, default="", server_default=""
    )
    metier: Mapped[str | None] = mapped_column(String(30))
    # [{"piece": "haut", "produit_id": "…", "couleur": "Vert bloc"}, …]
    pieces: Mapped[list[dict[str, str | None]]] = mapped_column(JSONB, nullable=False)
    position: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    est_active: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())


class Message(IdMixin, Base):
    """Message du fil d'une commande ou d'un devis, entre le client et l'équipe.

    Rien ne se modifie ni ne s'efface : un message se retire seulement s'il contient ce qui
    n'a rien à faire ici (une information de santé, par exemple) ; son texte et son image
    disparaissent alors, le retrait reste, daté, signé et motivé.

    Une proposition (état renseigné) est un message de l'équipe que le client accepte ou refuse
    en un clic : le texte accepté fait foi (texte à broder, couleur de remplacement, date…).
    """

    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint(f"auteur IN ({valeurs_sql(Auteur)})", name="auteur_valide"),
        CheckConstraint(
            f"etat IS NULL OR etat IN ({valeurs_sql(EtatProposition)})", name="etat_valide"
        ),
        CheckConstraint(
            f"etat IS NULL OR auteur = '{Auteur.EQUIPE}'", name="proposition_de_l_equipe"
        ),
        Index("ix_messages_fil", "commande_id", "cree_le"),
        # Messages de clients que l'équipe n'a pas encore lus : file de la gestion, alertes.
        Index(
            "ix_messages_a_lire",
            "commande_id",
            postgresql_where=text("auteur = 'client' AND lu_le IS NULL AND retire_le IS NULL"),
        ),
    )

    commande_id: Mapped[UUID] = mapped_column(
        ForeignKey("commandes.id", ondelete="CASCADE"), nullable=False
    )
    auteur: Mapped[str] = mapped_column(String(10), nullable=False)
    # Compte de l'auteur : membre de l'équipe, ou client connecté (vide avec le lien de suivi).
    auteur_id: Mapped[UUID | None] = mapped_column(Uuid)
    nom_auteur: Mapped[str] = mapped_column(
        String(120), nullable=False, default="", server_default=""
    )  # membre de l'équipe, montré à l'équipe seulement
    texte: Mapped[str] = mapped_column(Text, nullable=False)
    # Image jointe (logo, modèle de broderie) : nom du fichier, gardé hors du dossier public.
    image: Mapped[str | None] = mapped_column(String(60))
    etat: Mapped[str | None] = mapped_column(String(12))  # proposition seulement
    repondue_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lu_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # par l'autre partie
    notifie: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    retire_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retire_par: Mapped[UUID | None] = mapped_column(Uuid)
    motif_retrait: Mapped[str] = mapped_column(
        String(200), nullable=False, default="", server_default=""
    )
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_maintenant
    )


class DemandeContact(IdMixin, Base):
    """Message laissé sur la page « Nous contacter » : l'équipe rappelle ou répond sur WhatsApp,
    puis le marque traité. Le formulaire demande de n'écrire aucune information de santé."""

    __tablename__ = "demandes_contact"
    __table_args__ = (
        CheckConstraint(
            "objet IN ('question', 'commande', 'structure', 'partenariat', 'tenue', 'autre')",
            name="objet_valide",
        ),
        Index(
            "ix_demandes_contact_a_traiter", "cree_le", postgresql_where=text("traitee_le IS NULL")
        ),
    )

    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    telephone: Mapped[str] = mapped_column(String(20), nullable=False)  # E.164
    objet: Mapped[str] = mapped_column(String(20), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(20))  # commande concernée, si donnée
    message: Mapped[str] = mapped_column(Text, nullable=False)
    # Photo de la tenue souhaitée (nom du fichier, voir boutique.photos_demandes) : privée, lue
    # par l'équipe seule, effacée peu après le traitement.
    photo: Mapped[str | None] = mapped_column(String(80))
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_maintenant
    )
    traitee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    traitee_par: Mapped[UUID | None] = mapped_column(Uuid)


class Conseil(IdMixin, HorodatageMixin, Base):
    """Article de conseils écrit par l'équipe (entretien d'une blouse, choix d'une taille…).
    Texte simple : paragraphes, intertitres « ## » et listes « - ». Jamais de conseil médical."""

    __tablename__ = "conseils"

    slug: Mapped[str] = mapped_column(String(140), unique=True, nullable=False)
    titre: Mapped[str] = mapped_column(String(120), nullable=False)
    resume: Mapped[str] = mapped_column(String(300), nullable=False)
    corps: Mapped[str] = mapped_column(Text, nullable=False)
    image: Mapped[str | None] = mapped_column(String(300))  # /medias/produits/….webp
    publie_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # vide : brouillon


class StructureCliente(IdMixin, Base):
    """Structure cliente montrée dans « Ils nous font confiance », avec son accord écrit
    (le propriétaire le confirme en l'ajoutant)."""

    __tablename__ = "structures_clientes"

    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    ville: Mapped[str | None] = mapped_column(String(60))
    logo: Mapped[str | None] = mapped_column(String(300))
    position: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")


class Banniere(IdMixin, HorodatageMixin, Base):
    """Bannière de promotion de nos propres offres (campagnes, formations, matériel) : large en
    haut des pages, ou verticale sur le côté des grands écrans. Montrée entre ``debut`` et
    ``fin`` (dates de Bamako, comprises), une fois son image envoyée."""

    __tablename__ = "bannieres"
    __table_args__ = (
        CheckConstraint("emplacement IN ('haut', 'cote')", name="emplacement_valide"),
        CheckConstraint("fin IS NULL OR debut IS NULL OR fin >= debut", name="periode_valide"),
    )

    titre: Mapped[str] = mapped_column(String(120), nullable=False)  # texte de remplacement
    lien: Mapped[str] = mapped_column(String(300), nullable=False)
    emplacement: Mapped[str] = mapped_column(String(10), nullable=False)
    image: Mapped[str | None] = mapped_column(String(300))
    debut: Mapped[date | None] = mapped_column(Date)
    fin: Mapped[date | None] = mapped_column(Date)
    position: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    est_active: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())


class JournalAudit(JournalAuditMixin, Base):
    __tablename__ = "journal_audit"


class CompteurLimite(LimiteDebitMixin, Base):
    """Compteurs des limites de débit, partagés par les processus du service (socle.limites)."""

    __tablename__ = "limites_debit"
