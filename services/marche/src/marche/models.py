"""Boutiques, produits, commandes. Une commande réunit plusieurs boutiques ; chacune ne voit et ne
prépare que sa part (« sous-commande »).

Aucune donnée de santé, et aucun médicament (marche.referentiel).
"""

from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Double,
    ForeignKey,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from marche.referentiel import CATEGORIES, MOTIFS_SIGNALEMENT, MOYENS_PAIEMENT, TYPES_BOUTIQUE
from socle.audit import JournalAuditMixin
from socle.db import CONVENTION_NOMMAGE, HorodatageMixin, IdMixin
from socle.limites import LimiteDebitMixin


class StatutBoutique(StrEnum):
    EN_ATTENTE = "en_attente"
    OUVERTE = "ouverte"
    SUSPENDUE = "suspendue"
    REFUSEE = "refusee"
    FERMEE = "fermee"  # par son vendeur, qui a effacé ses données


class SourceBoutique(StrEnum):
    VENDEUR = "vendeur"
    BIBOU = "bibou"  # catalogue relu dans l'API de Bibou


class ModeRemise(StrEnum):
    LIVRAISON = "livraison"
    RETRAIT = "retrait"


class StatutCommande(StrEnum):
    RECUE = "recue"
    PRETE = "prete"
    EN_LIVRAISON = "en_livraison"  # le livreur est parti ; facultatif
    REMISE = "remise"
    ANNULEE = "annulee"


EN_COURS = (StatutCommande.RECUE, StatutCommande.PRETE, StatutCommande.EN_LIVRAISON)
AVIS_MINIMUM = 3  # en dessous, une note dirait plutôt qui l'a donnée


def _parmi(valeurs: Any) -> str:
    return ", ".join(f"'{v}'" for v in valeurs)


def _est_ouverte(ouvre_a: str, ferme_a: str, jours_fermes: list[int], instant: datetime) -> bool:
    """``instant`` à l'heure de Bamako (UTC). Une nuit appartient au jour où elle a commencé ; la
    même heure deux fois : ouvert jour et nuit."""
    jour, heure = instant.weekday(), f"{instant:%H:%M}"
    if ouvre_a == ferme_a:
        return jour not in jours_fermes
    if ouvre_a < ferme_a:
        return jour not in jours_fermes and ouvre_a <= heure < ferme_a
    if heure >= ouvre_a:
        return jour not in jours_fermes
    return heure < ferme_a and (jour - 1) % 7 not in jours_fermes


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=CONVENTION_NOMMAGE)


class Boutique(IdMixin, HorodatageMixin, Base):
    __tablename__ = "boutiques"
    __table_args__ = (
        CheckConstraint(f"statut IN ({_parmi(StatutBoutique)})", name="statut_valide"),
        CheckConstraint(f"source IN ({_parmi(SourceBoutique)})", name="source_valide"),
        CheckConstraint(f"type IN ({_parmi(TYPES_BOUTIQUE)})", name="type_valide"),
        CheckConstraint("frais_livraison >= 0", name="frais_positifs"),
        CheckConstraint("(latitude IS NULL) = (longitude IS NULL)", name="position_entiere"),
    )

    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    nom: Mapped[str] = mapped_column(String(80), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    quartier: Mapped[str] = mapped_column(String(80), nullable=False)
    adresse: Mapped[str] = mapped_column(String(200), nullable=False, default="", server_default="")
    telephone: Mapped[str] = mapped_column(
        String(20), nullable=False, default="", server_default=""
    )
    horaires: Mapped[str] = mapped_column(
        String(120), nullable=False, default="", server_default=""
    )
    # Position de la boutique (publique). Celle du client reste sur son téléphone, qui calcule
    # lui-même la distance.
    latitude: Mapped[float | None] = mapped_column(Double)
    longitude: Mapped[float | None] = mapped_column(Double)
    photo: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")
    livre: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())
    retrait: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())
    frais_livraison: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    # Texte libre et court (« 25 min », « le lendemain ») : ce que le vendeur annonce.
    delai_livraison: Mapped[str] = mapped_column(
        String(40), nullable=False, default="", server_default=""
    )
    # Prix selon le quartier ou la distance : [{"nom", "prix"}] ; vide : un seul prix partout.
    # frais_livraison garde alors le plus bas (« dès »).
    zones_livraison: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    # « 08:00 » ; vides : heures inconnues, seul le texte des horaires est montré.
    ouvre_a: Mapped[str] = mapped_column(String(5), nullable=False, default="", server_default="")
    ferme_a: Mapped[str] = mapped_column(String(5), nullable=False, default="", server_default="")
    # 0 : lundi … 6 : dimanche.
    jours_fermes: Mapped[list[int]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    en_pause: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    statut: Mapped[str] = mapped_column(
        String(20), nullable=False, default=StatutBoutique.EN_ATTENTE
    )
    motif: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")
    est_verifiee: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    source: Mapped[str] = mapped_column(
        String(20), nullable=False, default=SourceBoutique.VENDEUR, server_default="vendeur"
    )
    # Le compte qui la tient, prévenu des commandes. Vide : personne (Bibou avant son réglage).
    proprietaire_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)

    # L'équipe relit chaque produit avant sa mise en vente ; elle l'arrête quand elle connaît bien
    # la boutique.
    relecture: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())
    # Trace du contrôle, lue par l'équipe seule.
    rccm: Mapped[str] = mapped_column(String(60), nullable=False, default="", server_default="")
    visitee_le: Mapped[date | None] = mapped_column(Date)
    controlee_par: Mapped[str] = mapped_column(
        String(120), nullable=False, default="", server_default=""
    )
    note_controle: Mapped[str] = mapped_column(
        String(500), nullable=False, default="", server_default=""
    )
    # Notes des clients servis (SousCommande.note) : tenues ici pour ne pas les recompter.
    notes_somme: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    notes_nombre: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")

    @property
    def est_en_vente(self) -> bool:
        return self.statut == StatutBoutique.OUVERTE and not self.en_pause

    @property
    def ouverte_maintenant(self) -> bool | None:
        """None : la boutique n'a pas donné ses heures."""
        if not self.ouvre_a:
            return None
        return _est_ouverte(self.ouvre_a, self.ferme_a, self.jours_fermes, datetime.now(UTC))

    @property
    def note(self) -> float | None:
        if self.notes_nombre < AVIS_MINIMUM:
            return None
        return round(self.notes_somme / self.notes_nombre, 1)


class Produit(IdMixin, HorodatageMixin, Base):
    __tablename__ = "produits"
    __table_args__ = (
        CheckConstraint("prix > 0", name="prix_positif"),
        CheckConstraint("stock IS NULL OR stock >= 0", name="stock_positif"),
        CheckConstraint(f"categorie IN ({_parmi(CATEGORIES)})", name="categorie_valide"),
        UniqueConstraint("boutique_id", "reference_source", name="uq_produits_reference_source"),
    )

    boutique_id: Mapped[UUID] = mapped_column(
        ForeignKey("boutiques.id", ondelete="CASCADE"), index=True, nullable=False
    )
    nom: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    categorie: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    prix: Mapped[int] = mapped_column(nullable=False)  # FCFA ; le plus bas s'il y a des choix
    stock: Mapped[int | None] = mapped_column()  # vide : le vendeur ne le compte pas
    photo: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")
    # Tailles, couleurs : [{"cle", "libelle", "prix", "disponible", "stock"}] ; vide : produit
    # simple. « stock » absent ou vide : pas compté.
    choix: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    est_visible: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())
    # Relu par l'équipe, ou mis en vente sans relecture (Boutique.relecture).
    est_relu: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    # Retiré par l'équipe : le vendeur voit le motif et ne peut pas le remettre lui-même.
    motif_retrait: Mapped[str] = mapped_column(
        String(300), nullable=False, default="", server_default=""
    )
    # Catalogue relu chez Bibou : son identifiant là-bas, et s'il y est encore en vente.
    reference_source: Mapped[str | None] = mapped_column(String(200))
    est_disponible: Mapped[bool] = mapped_column(
        nullable=False, default=True, server_default=true()
    )

    boutique: Mapped[Boutique] = relationship(lazy="raise")

    @property
    def attend_sa_photo(self) -> bool:
        """Un vendeur montre ce qu'il vend ; les photos de Bibou se tiennent dans Bibou."""
        return not self.photo and self.boutique.source != SourceBoutique.BIBOU


class Commande(IdMixin, HorodatageMixin, Base):
    __tablename__ = "commandes"
    __table_args__ = (
        CheckConstraint(f"mode IN ({_parmi(ModeRemise)})", name="mode_valide"),
        CheckConstraint(f"paiement IN ({_parmi(MOYENS_PAIEMENT)})", name="paiement_valide"),
    )

    reference: Mapped[str] = mapped_column(String(12), unique=True, nullable=False)
    # Empreinte de la clé tirée par le téléphone : elle ouvre le suivi, et un envoi répété sur un
    # réseau lent retrouve la même commande au lieu d'en créer une seconde.
    cle_empreinte: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    compte_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    telephone: Mapped[str] = mapped_column(String(20), nullable=False)
    # « livraison » dès qu'une boutique livre ; chaque part a le sien.
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    adresse: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")
    paiement: Mapped[str] = mapped_column(String(20), nullable=False)
    est_anonyme: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())

    parts: Mapped[list["SousCommande"]] = relationship(
        lazy="raise", back_populates="commande", order_by="SousCommande.id"
    )


class SousCommande(IdMixin, HorodatageMixin, Base):
    __tablename__ = "sous_commandes"
    __table_args__ = (
        UniqueConstraint("commande_id", "boutique_id", name="uq_sous_commandes_boutique"),
        CheckConstraint(f"statut IN ({_parmi(StatutCommande)})", name="statut_valide"),
        CheckConstraint(f"mode IN ({_parmi(ModeRemise)})", name="mode_valide"),
        CheckConstraint("note BETWEEN 1 AND 5", name="note_valide"),
    )

    commande_id: Mapped[UUID] = mapped_column(
        ForeignKey("commandes.id", ondelete="CASCADE"), nullable=False
    )
    boutique_id: Mapped[UUID] = mapped_column(
        ForeignKey("boutiques.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    statut: Mapped[str] = mapped_column(String(20), nullable=False, default=StatutCommande.RECUE)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    zone: Mapped[str] = mapped_column(String(60), nullable=False, default="", server_default="")
    frais_livraison: Mapped[int] = mapped_column(nullable=False)
    total_produits: Mapped[int] = mapped_column(nullable=False)
    motif: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")
    prete_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    close_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Donnée par le client une fois servi ; la boutique n'en voit que la moyenne.
    note: Mapped[int | None] = mapped_column()
    # Commande sans réponse : la boutique rappelée, puis l'équipe prévenue (marche.rappels).
    rappel_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    alerte_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Vendu ou annulé chez Bibou, pas encore dit à son stock (marche.bibou.dire_les_ventes).
    stock_a_dire: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )

    commande: Mapped[Commande] = relationship(lazy="raise", back_populates="parts")
    boutique: Mapped[Boutique] = relationship(lazy="raise")
    lignes: Mapped[list["Ligne"]] = relationship(lazy="raise", order_by="Ligne.id")


class Ligne(IdMixin, Base):
    """Le nom et le prix sont recopiés : une commande passée ne change plus."""

    __tablename__ = "lignes"
    __table_args__ = (CheckConstraint("quantite > 0", name="quantite_positive"),)

    sous_commande_id: Mapped[UUID] = mapped_column(
        ForeignKey("sous_commandes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    produit_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("produits.id", ondelete="SET NULL"), index=True
    )
    nom: Mapped[str] = mapped_column(String(200), nullable=False)
    choix: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    cle_choix: Mapped[str] = mapped_column(
        String(60), nullable=False, default="", server_default=""
    )
    prix_unitaire: Mapped[int] = mapped_column(nullable=False)
    quantite: Mapped[int] = mapped_column(nullable=False)
    # Manquait à la préparation : le client ne le reçoit pas et ne le paie pas.
    retiree: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())


class Signalement(IdMixin, HorodatageMixin, Base):
    """« Signaler ce produit » : un motif choisi dans une liste, sans texte ni nom."""

    __tablename__ = "signalements"
    __table_args__ = (
        CheckConstraint(f"motif IN ({_parmi(MOTIFS_SIGNALEMENT)})", name="motif_valide"),
    )

    produit_id: Mapped[UUID] = mapped_column(
        ForeignKey("produits.id", ondelete="CASCADE"), index=True, nullable=False
    )
    motif: Mapped[str] = mapped_column(String(20), nullable=False)
    traite_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class JournalAudit(JournalAuditMixin, Base):
    __tablename__ = "journal_audit"


class LimiteDebit(LimiteDebitMixin, Base):
    __tablename__ = "limites_debit"
