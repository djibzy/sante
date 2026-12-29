"""Centres de santé, erreurs signalées par le public, équipe.

Des établissements seulement : aucun nom de soignant, aucune donnée de santé, aucune note. Une
place dans la liste ne s'achète pas : il n'existe pas de champ pour cela.
"""

from datetime import date, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Double,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    String,
    UniqueConstraint,
    Uuid,
    false,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from annuaire.referentiel import MOTIFS_SIGNALEMENT, TYPES
from socle.audit import JournalAuditMixin
from socle.db import CONVENTION_NOMMAGE, HorodatageMixin, IdMixin
from socle.limites import LimiteDebitMixin
from socle.publication import DemandePublicationMixin


class StatutCentre(StrEnum):
    BROUILLON = "brouillon"  # jamais vérifié : invisible du public
    EN_LIGNE = "en_ligne"
    RETIRE = "retire"


class ModeVerification(StrEnum):
    TELEPHONE = "telephone"
    SUR_PLACE = "sur_place"


class RoleMembre(StrEnum):
    GESTION = "annuaire:admin"
    VERIFICATION = "annuaire:verificateur"


def _valeurs(codes: Any) -> str:
    return ", ".join(f"'{getattr(c, 'value', c)}'" for c in codes)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=CONVENTION_NOMMAGE)


class Centre(IdMixin, HorodatageMixin, Base):
    __tablename__ = "centres"
    __table_args__ = (
        CheckConstraint(f"statut IN ({_valeurs(StatutCentre)})", name="statut_valide"),
        CheckConstraint(f"type IN ({_valeurs(TYPES)})", name="type_valide"),
        CheckConstraint(
            f"verifie_mode IS NULL OR verifie_mode IN ({_valeurs(ModeVerification)})",
            name="mode_valide",
        ),
        # La règle de l'annuaire, tenue par la base : rien en ligne sans vérification.
        CheckConstraint(
            "statut <> 'en_ligne' OR (verifie_le IS NOT NULL AND verifie_mode IS NOT NULL)",
            name="en_ligne_verifie",
        ),
        CheckConstraint("(latitude IS NULL) = (longitude IS NULL)", name="position_entiere"),
    )

    nom: Mapped[str] = mapped_column(String(160), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    # Code du référentiel, contrôlé par l'API : la liste s'allongera avec les villes.
    commune: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    quartier: Mapped[str] = mapped_column(String(80), nullable=False)
    # Comment trouver : « face à la mairie ». Les rues ont rarement un numéro.
    repere: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    telephone: Mapped[str] = mapped_column(String(20), nullable=False)
    telephone_2: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    toujours_ouvert: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    # Sept jours, lundi d'abord : {"ouvre": "08:00", "ferme": "16:00"} ou null (fermé). La pause de
    # midi s'y ajoute : "pause_debut" et "pause_fin".
    horaires: Mapped[list[dict[str, str] | None]] = mapped_column(JSONB, nullable=False)
    ferme_les_feries: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    services: Mapped[list[str]] = mapped_column(ARRAY(String(20)), nullable=False)
    latitude: Mapped[float | None] = mapped_column(Double)
    longitude: Mapped[float | None] = mapped_column(Double)

    statut: Mapped[str] = mapped_column(
        String(20), index=True, nullable=False, default=StatutCentre.BROUILLON
    )
    motif_retrait: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    verifie_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verifie_par: Mapped[UUID | None] = mapped_column(Uuid)
    verifie_mode: Mapped[str | None] = mapped_column(String(20))
    # Appels ou visites sans réponse depuis la dernière vérification.
    essais: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    dernier_essai_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    signalements: Mapped[list["Signalement"]] = relationship(
        lazy="raise", order_by="Signalement.id", cascade="all, delete-orphan", passive_deletes=True
    )


class Signalement(IdMixin, Base):
    """Une erreur signalée, pas encore traitée ; effacée à la vérification suivante. Ne dit pas
    qui a signalé."""

    __tablename__ = "signalements"
    __table_args__ = (
        CheckConstraint(f"motif IN ({_valeurs(MOTIFS_SIGNALEMENT)})", name="motif_valide"),
        # Dix personnes qui signalent la même erreur font une ligne.
        UniqueConstraint("centre_id", "motif", name="uq_signalements_centre_motif"),
    )

    centre_id: Mapped[UUID] = mapped_column(
        ForeignKey("centres.id", ondelete="CASCADE"), nullable=False
    )
    motif: Mapped[str] = mapped_column(String(20), nullable=False)
    signale_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MembreEquipe(IdMixin, HorodatageMixin, Base):
    """Qui a reçu un rôle depuis l'écran de l'équipe. Le droit lui-même vit dans Comptes."""

    __tablename__ = "membres_equipe"
    __table_args__ = (
        UniqueConstraint("compte_id", "role", name="uq_membres_equipe_role"),
        CheckConstraint(f"role IN ({_valeurs(RoleMembre)})", name="role_valide"),
    )

    compte_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    telephone: Mapped[str] = mapped_column(String(20), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False)


class JourFerie(IdMixin, Base):
    """Une fête dont la date change chaque année (Ramadan, Tabaski, Maouloud…), saisie par la
    gestion quand elle est annoncée. Les fêtes à date fixe sont dans `annuaire.feries`."""

    __tablename__ = "jours_feries"

    jour: Mapped[date] = mapped_column(Date, unique=True, nullable=False)
    nom: Mapped[str] = mapped_column(String(80), nullable=False)


class Voix(IdMixin, HorodatageMixin, Base):
    """Le nom d'un besoin dit en bambara, enregistré par l'équipe : quelques secondes, gardées en
    base. Sans enregistrement, le site ne montre pas de bouton."""

    __tablename__ = "voix"

    service: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    type_mime: Mapped[str] = mapped_column(String(20), nullable=False)
    contenu: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)


class Compteur(IdMixin, Base):
    """Combien de fois par jour une porte est ouverte ou un besoin cherché. Rien sur la personne :
    ni adresse, ni appareil, ni compte, ni les mots qu'elle a tapés."""

    __tablename__ = "compteurs"
    __table_args__ = (
        UniqueConstraint("jour", "quoi", "cle", "commune", name="uq_compteurs_jour_cle"),
    )

    jour: Mapped[date] = mapped_column(Date, nullable=False)
    quoi: Mapped[str] = mapped_column(String(20), nullable=False)
    cle: Mapped[str] = mapped_column(String(20), nullable=False)
    commune: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    nombre: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sans_reponse: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class DemandePublication(DemandePublicationMixin, Base):
    """Une mise en ligne qui attend l'accord de la direction (socle.publication)."""


class JournalAudit(JournalAuditMixin, Base):
    __tablename__ = "journal_audit"


class CompteurLimite(LimiteDebitMixin, Base):
    __tablename__ = "limites_debit"


# Le même centre écrit deux fois dans la même commune, aux accents et majuscules près.
Index(
    "uq_centres_nom_commune",
    text("immutable_unaccent(lower(nom))"),
    Centre.commune,
    unique=True,
)
