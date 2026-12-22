"""Professionnels de santé, photos de leurs diplômes, annonces (emploi, formation continue), canal.

Aucune donnée de santé : ni un professionnel ni un message ne doit parler d'un patient.
"""

from datetime import date, datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from socle.audit import JournalAuditMixin
from socle.db import CONVENTION_NOMMAGE, HorodatageMixin, IdMixin
from socle.limites import LimiteDebitMixin


class Metier(StrEnum):
    INFIRMIER = "infirmier"
    SAGE_FEMME = "sage_femme"
    MEDECIN = "medecin"
    PHARMACIEN = "pharmacien"
    TECHNICIEN = "technicien"
    AIDE_SOIGNANT = "aide_soignant"
    AUTRE = "autre"


class StatutProfil(StrEnum):
    EN_ATTENTE = "en_attente"
    VALIDE = "valide"
    REFUSE = "refuse"
    SUSPENDU = "suspendu"


class TypeAnnonce(StrEnum):
    EMPLOI = "emploi"
    FORMATION = "formation"


class Theme(StrEnum):
    """Le thème d'une formation, pour le catalogue public."""

    SOINS = "soins"
    URGENCES = "urgences"
    MERE_ENFANT = "mere_enfant"
    MEDICAMENTS = "medicaments"
    LABORATOIRE = "laboratoire"
    HYGIENE = "hygiene"
    PREVENTION = "prevention"
    GESTION = "gestion"
    NUMERIQUE = "numerique"
    AUTRE = "autre"


class EtatFormation(StrEnum):
    """Ce que le catalogue affiche ; se déduit des dates (professionnels.routes.catalogue)."""

    OUVERT = "ouvert"
    BIENTOT = "bientot"
    CLOS = "clos"  # complète, ou inscriptions finies, mais pas encore commencée
    EN_COURS = "en_cours"
    TERMINE = "termine"


class StatutAnnonce(StrEnum):
    PROPOSEE = "proposee"  # écrite par un professionnel, à relire par la gestion
    PUBLIEE = "publiee"
    REFUSEE = "refusee"
    RETIREE = "retiree"
    POURVUE = "pourvue"  # la personne est trouvée, ou la formation est complète


class RoleMembre(StrEnum):
    GESTION = "professionnels:admin"
    MODERATION = "professionnels:moderateur"


def _valeurs(enumeration: type[StrEnum]) -> str:
    return ", ".join(f"'{v.value}'" for v in enumeration)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=CONVENTION_NOMMAGE)


class Profil(IdMixin, HorodatageMixin, Base):
    __tablename__ = "profils"
    __table_args__ = (
        CheckConstraint(f"statut IN ({_valeurs(StatutProfil)})", name="statut_valide"),
        CheckConstraint(f"metier IN ({_valeurs(Metier)})", name="metier_valide"),
    )

    compte_id: Mapped[UUID] = mapped_column(Uuid, unique=True, nullable=False)
    numero: Mapped[int] = mapped_column(Integer, Identity(start=1), unique=True, nullable=False)
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    metier: Mapped[str] = mapped_column(String(20), nullable=False)
    specialite: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    lieu_travail: Mapped[str] = mapped_column(String(160), nullable=False)
    service: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    ville: Mapped[str] = mapped_column(String(80), nullable=False)
    # Numéro d'inscription au tableau de l'Ordre, s'il en a un ; vu par les modérateurs seuls.
    numero_ordre: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    statut: Mapped[str] = mapped_column(String(20), nullable=False, default=StatutProfil.EN_ATTENTE)
    motif: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    demande_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decide_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decide_par: Mapped[UUID | None] = mapped_column(Uuid)
    # Consentements séparés, chacun révocable.
    alertes_emploi: Mapped[bool] = mapped_column(nullable=False, default=False)
    alertes_formation: Mapped[bool] = mapped_column(nullable=False, default=False)
    notice_version: Mapped[str] = mapped_column(String(20), nullable=False)
    notice_acceptee_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    photos: Mapped[list["Photo"]] = relationship(
        lazy="raise", order_by="Photo.id", cascade="all, delete-orphan", passive_deletes=True
    )

    @property
    def identifiant(self) -> str | None:
        """Donné une fois le diplôme vérifié : « YP-26-0001 »."""
        if self.statut != StatutProfil.VALIDE:
            return None
        return f"YP-{self.cree_le:%y}-{self.numero:04d}"


class Photo(IdMixin, Base):
    """Une photo du diplôme, chiffrée. Effacée quelques semaines après la décision."""

    __tablename__ = "photos_diplomes"

    profil_id: Mapped[UUID] = mapped_column(
        ForeignKey("profils.id", ondelete="CASCADE"), index=True, nullable=False
    )
    contenu: Mapped[bytes] = mapped_column(LargeBinary, nullable=False, deferred=True)


class Annonce(IdMixin, HorodatageMixin, Base):
    """Une offre d'emploi ou une formation continue."""

    __tablename__ = "annonces"
    __table_args__ = (
        CheckConstraint(f"type IN ({_valeurs(TypeAnnonce)})", name="type_valide"),
        CheckConstraint(f"statut IN ({_valeurs(StatutAnnonce)})", name="statut_valide"),
        CheckConstraint("cout_fcfa IS NULL OR cout_fcfa >= 0", name="cout_positif"),
        CheckConstraint(f"theme IN ('', {_valeurs(Theme)})", name="theme_valide"),
        CheckConstraint("NOT publique OR type = 'formation'", name="publique_formation"),
    )

    type: Mapped[str] = mapped_column(String(20), nullable=False)
    statut: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    titre: Mapped[str] = mapped_column(String(160), nullable=False)
    structure: Mapped[str] = mapped_column(String(160), nullable=False)
    lieu: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    contact: Mapped[str] = mapped_column(String(200), nullable=False)
    contrat: Mapped[str] = mapped_column(String(60), nullable=False, default="")  # emploi
    cout_fcfa: Mapped[int | None] = mapped_column(Integer)  # formation ; 0 : gratuite
    debut_le: Mapped[date | None] = mapped_column(Date)
    # Dernier jour pour répondre : passé, les membres ne voient plus l'annonce. Vide seulement pour
    # une formation dont les inscriptions ne sont pas ouvertes.
    date_limite: Mapped[date | None] = mapped_column(Date)
    # Métiers visés ; vide : tous.
    metiers: Mapped[list[str]] = mapped_column(ARRAY(String(20)), nullable=False, default=list)
    auteur_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("profils.id", ondelete="SET NULL"), index=True
    )
    motif: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    publiee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Formations seulement. « publique » : dans le catalogue ouvert à tous, contact compris.
    publique: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    theme: Mapped[str] = mapped_column(String(20), nullable=False, default="", server_default="")
    ville: Mapped[str] = mapped_column(String(80), nullable=False, default="", server_default="")
    en_ligne: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    fin_le: Mapped[date | None] = mapped_column(Date)
    lien: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")
    inscriptions_ouvertes: Mapped[bool] = mapped_column(
        nullable=False, default=True, server_default=true()
    )

    auteur: Mapped[Profil | None] = relationship(lazy="raise")


class Message(IdMixin, HorodatageMixin, Base):
    """Le canal privé. Un message ne se modifie pas ; retiré, son texte disparaît."""

    __tablename__ = "messages"

    # Vide : écrit par l'équipe.
    auteur_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("profils.id", ondelete="CASCADE"), index=True
    )
    texte: Mapped[str] = mapped_column(Text, nullable=False)
    retire_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    signale: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())

    auteur: Mapped[Profil | None] = relationship(lazy="raise")


class Reglages(Base):
    """Une seule ligne, tenue par la gestion."""

    __tablename__ = "reglages"
    __table_args__ = (CheckConstraint("id = 1", name="ligne_unique"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False, default=1)
    # Fermé tant que la collecte des diplômes n'est pas en règle (APDP, avis d'un juriste).
    depots_ouverts: Mapped[bool] = mapped_column(nullable=False, default=False)
    lien_telegram: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    # Cités dans la notice.
    responsable: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    contact: Mapped[str] = mapped_column(String(160), nullable=False, default="")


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


class JournalAudit(JournalAuditMixin, Base):
    __tablename__ = "journal_audit"


class CompteurLimite(LimiteDebitMixin, Base):
    __tablename__ = "limites_debit"
