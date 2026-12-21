"""Promotions, inscriptions, séries de questions (exercices et quiz), tentatives, exposés,
questions proposées par les étudiants.

Aucune donnée de santé : les questions portent sur des cours, jamais sur une personne.
"""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    MetaData,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from socle.audit import JournalAuditMixin
from socle.db import CONVENTION_NOMMAGE, HorodatageMixin, IdMixin
from socle.limites import LimiteDebitMixin


class StatutInscription(StrEnum):
    EN_ATTENTE = "en_attente"
    ACCEPTEE = "acceptee"
    REFUSEE = "refusee"


class TypeSerie(StrEnum):
    EXERCICE = "exercice"  # sans chronomètre, corrigé question par question
    QUIZ = "quiz"  # chronométré, une tentative, corrigé et classé après la fermeture


class StatutSerie(StrEnum):
    BROUILLON = "brouillon"
    RELUE = "relue"
    PUBLIEE = "publiee"


class StatutProposition(StrEnum):
    EN_ATTENTE = "en_attente"
    RETENUE = "retenue"
    REFUSEE = "refusee"


class RoleMembre(StrEnum):
    GESTION = "formation:admin"
    RELECTURE = "formation:relecteur"


def _valeurs(enumeration: type[StrEnum]) -> str:
    return ", ".join(f"'{v.value}'" for v in enumeration)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=CONVENTION_NOMMAGE)


class Promotion(IdMixin, HorodatageMixin, Base):
    """Une classe d'une école. Le code d'invitation se donne aux étudiants ; il ne suffit pas :
    l'équipe accepte chaque inscription."""

    __tablename__ = "promotions"
    __table_args__ = (CheckConstraint("annee BETWEEN 1 AND 3", name="annee_valide"),)

    ecole: Mapped[str] = mapped_column(String(160), nullable=False)
    filiere: Mapped[str] = mapped_column(String(120), nullable=False)
    annee: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    classe: Mapped[str] = mapped_column(String(60), nullable=False, default="", server_default="")
    code: Mapped[str] = mapped_column(String(12), unique=True, nullable=False)
    lien_telegram: Mapped[str] = mapped_column(
        String(200), nullable=False, default="", server_default=""
    )
    est_ouverte: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())


class Inscription(IdMixin, HorodatageMixin, Base):
    __tablename__ = "inscriptions"
    __table_args__ = (
        UniqueConstraint("promotion_id", "compte_id", name="uq_inscriptions_personne"),
        CheckConstraint(f"statut IN ({_valeurs(StatutInscription)})", name="statut_valide"),
    )

    promotion_id: Mapped[UUID] = mapped_column(
        ForeignKey("promotions.id", ondelete="CASCADE"), nullable=False
    )
    compte_id: Mapped[UUID] = mapped_column(Uuid, index=True, nullable=False)
    numero: Mapped[int] = mapped_column(Integer, Identity(start=1), unique=True, nullable=False)
    nom: Mapped[str] = mapped_column(String(120), nullable=False)  # vu par l'équipe seule
    pseudonyme: Mapped[str] = mapped_column(String(40), nullable=False)  # vu au classement
    statut: Mapped[str] = mapped_column(
        String(20), nullable=False, default=StatutInscription.EN_ATTENTE
    )
    notice_version: Mapped[str] = mapped_column(String(20), nullable=False)
    notice_acceptee_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    promotion: Mapped[Promotion] = relationship(lazy="raise")

    @property
    def matricule(self) -> str | None:
        """Donné une fois l'inscription acceptée : « YS-26-0001 »."""
        if self.statut != StatutInscription.ACCEPTEE:
            return None
        return f"YS-{self.cree_le:%y}-{self.numero:04d}"


class Serie(IdMixin, HorodatageMixin, Base):
    """Une série de questions pour une promotion : exercice ou quiz."""

    __tablename__ = "series"
    __table_args__ = (
        CheckConstraint(f"type IN ({_valeurs(TypeSerie)})", name="type_valide"),
        CheckConstraint(f"statut IN ({_valeurs(StatutSerie)})", name="statut_valide"),
        CheckConstraint(
            "type <> 'quiz' OR (secondes_par_question IS NOT NULL AND ferme_le IS NOT NULL)",
            name="quiz_chronometre",
        ),
        CheckConstraint(
            "secondes_par_question IS NULL OR secondes_par_question BETWEEN 10 AND 600",
            name="secondes_valides",
        ),
        CheckConstraint("ferme_le IS NULL OR ferme_le > ouvre_le", name="dates_coherentes"),
    )

    promotion_id: Mapped[UUID] = mapped_column(
        ForeignKey("promotions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    titre: Mapped[str] = mapped_column(String(160), nullable=False)
    consigne: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    statut: Mapped[str] = mapped_column(String(20), nullable=False, default=StatutSerie.BROUILLON)
    ouvre_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ferme_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    secondes_par_question: Mapped[int | None] = mapped_column(SmallInteger)
    # Le grand exercice du mois : la même série, annoncée comme telle.
    est_mensuelle: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    relue_par: Mapped[str] = mapped_column(
        String(120), nullable=False, default="", server_default=""
    )
    relue_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    promotion: Mapped[Promotion] = relationship(lazy="raise")
    questions: Mapped[list["Question"]] = relationship(
        lazy="raise", order_by="Question.rang", cascade="all, delete-orphan", passive_deletes=True
    )


class Question(IdMixin, Base):
    __tablename__ = "questions"
    __table_args__ = (UniqueConstraint("serie_id", "rang", name="uq_questions_rang"),)

    serie_id: Mapped[UUID] = mapped_column(
        ForeignKey("series.id", ondelete="CASCADE"), nullable=False
    )
    rang: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    enonce: Mapped[str] = mapped_column(Text, nullable=False)
    choix: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    # Positions des bonnes réponses dans « choix » ; il les faut toutes, et rien d'autre.
    bonnes: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), nullable=False)
    explication: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")


class Tentative(IdMixin, Base):
    """Une seule par étudiant et par série ; un exercice peut être recommencé (elle est refaite)."""

    __tablename__ = "tentatives"
    __table_args__ = (
        UniqueConstraint("serie_id", "inscription_id", name="uq_tentatives_etudiant"),
    )

    serie_id: Mapped[UUID] = mapped_column(
        ForeignKey("series.id", ondelete="CASCADE"), nullable=False
    )
    inscription_id: Mapped[UUID] = mapped_column(
        ForeignKey("inscriptions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ordre: Mapped[list[str]] = mapped_column(JSONB, nullable=False)  # questions mélangées
    commencee_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    terminee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Un exercice refait compte toujours comme fait dans la progression.
    deja_terminee: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default="false"
    )
    score: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    duree_ms: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")

    reponses: Mapped[list["Reponse"]] = relationship(
        lazy="raise",
        order_by="Reponse.servie_le",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Reponse(IdMixin, Base):
    """Créée quand la question est servie : c'est l'heure du serveur qui compte. Recharger la
    page rend la même question avec le temps qui reste."""

    __tablename__ = "reponses"
    __table_args__ = (UniqueConstraint("tentative_id", "question_id", name="uq_reponses_question"),)

    tentative_id: Mapped[UUID] = mapped_column(
        ForeignKey("tentatives.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[UUID] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    servie_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    repondue_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    choix: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), nullable=False, default=list)
    correcte: Mapped[bool] = mapped_column(nullable=False, default=False)
    hors_delai: Mapped[bool] = mapped_column(nullable=False, default=False)


class Expose(IdMixin, HorodatageMixin, Base):
    """Un exposé planifié, présenté par un ou plusieurs étudiants de la promotion, puis noté."""

    __tablename__ = "exposes"
    __table_args__ = (
        CheckConstraint("note IS NULL OR note BETWEEN 0 AND 20", name="note_sur_vingt"),
    )

    promotion_id: Mapped[UUID] = mapped_column(
        ForeignKey("promotions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    titre: Mapped[str] = mapped_column(String(160), nullable=False)
    consigne: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    lieu: Mapped[str] = mapped_column(String(160), nullable=False, default="", server_default="")
    prevu_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Adresse https du support (Drive, PDF en ligne…) : aucun fichier n'est déposé ici.
    support: Mapped[str] = mapped_column(String(500), nullable=False, default="", server_default="")
    note: Mapped[int | None] = mapped_column(SmallInteger)
    appreciation: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")

    orateurs: Mapped[list["Orateur"]] = relationship(
        lazy="raise", cascade="all, delete-orphan", passive_deletes=True
    )


class Orateur(Base):
    __tablename__ = "orateurs"

    expose_id: Mapped[UUID] = mapped_column(
        ForeignKey("exposes.id", ondelete="CASCADE"), primary_key=True
    )
    inscription_id: Mapped[UUID] = mapped_column(
        ForeignKey("inscriptions.id", ondelete="CASCADE"), primary_key=True, index=True
    )

    inscription: Mapped[Inscription] = relationship(lazy="raise")


class Proposition(IdMixin, HorodatageMixin, Base):
    """Une question écrite par un étudiant. Retenue, elle est recopiée dans un brouillon, qui doit
    encore être relu par le professionnel de santé comme toute autre question."""

    __tablename__ = "propositions"
    __table_args__ = (
        CheckConstraint(f"statut IN ({_valeurs(StatutProposition)})", name="statut_valide"),
    )

    inscription_id: Mapped[UUID] = mapped_column(
        ForeignKey("inscriptions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    enonce: Mapped[str] = mapped_column(Text, nullable=False)
    choix: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    bonnes: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), nullable=False)
    explication: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    statut: Mapped[str] = mapped_column(
        String(20), nullable=False, default=StatutProposition.EN_ATTENTE
    )
    motif: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")

    inscription: Mapped[Inscription] = relationship(lazy="raise")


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


class RappelEnvoye(Base):
    """« fermeture:<série> », « expose:<exposé> » : un rappel ne part qu'une fois."""

    __tablename__ = "rappels_envoyes"

    cle: Mapped[str] = mapped_column(String(80), primary_key=True)
    envoye_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class JournalAudit(JournalAuditMixin, Base):
    __tablename__ = "journal_audit"


class CompteurLimite(LimiteDebitMixin, Base):
    __tablename__ = "limites_debit"
