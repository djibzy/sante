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
    func,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from socle.audit import JournalAuditMixin
from socle.db import CONVENTION_NOMMAGE, HorodatageMixin, IdMixin
from socle.limites import LimiteDebitMixin
from socle.publication import DemandePublicationMixin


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


class StatutGroupe(StrEnum):
    PROPOSE = "propose"  # demandé par un membre, à relire par les modérateurs
    OUVERT = "ouvert"
    FERME = "ferme"  # se lit encore, ne s'écrit plus
    REFUSE = "refuse"


class MotifSignalement(StrEnum):
    PATIENT = "patient"  # masqué tout de suite, avant même la relecture
    IDENTITE = "identite"
    IRRESPECT = "irrespect"
    DANGER = "danger"
    AUTRE = "autre"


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
    # « Je cherche un poste » : la gestion voit alors son métier, sa ville et ce contact. S'éteint
    # seul après quelques mois (professionnels.entretien).
    disponible_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disponible_contact: Mapped[str] = mapped_column(
        String(20), nullable=False, default="", server_default=""
    )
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


class Changement(IdMixin, HorodatageMixin, Base):
    """Un nouveau diplôme envoyé par une personne déjà vérifiée (autre métier, autre nom). Sa fiche
    et son accès ne bougent pas tant qu'un modérateur n'a pas décidé ; accepté, il s'efface."""

    __tablename__ = "changements"
    __table_args__ = (
        CheckConstraint(f"metier IN ({_valeurs(Metier)})", name="metier_valide"),
        CheckConstraint("statut IN ('en_attente', 'refuse')", name="statut_valide"),
    )

    profil_id: Mapped[UUID] = mapped_column(
        ForeignKey("profils.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    metier: Mapped[str] = mapped_column(String(20), nullable=False)
    specialite: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    numero_ordre: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    statut: Mapped[str] = mapped_column(String(20), nullable=False)
    motif: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    demande_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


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
        # Jamais d'argent autour d'un emploi : seule une formation se met en avant.
        CheckConstraint(
            "mise_en_avant_jusqu_au IS NULL OR type = 'formation'", name="mise_en_avant_formation"
        ),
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

    # Le formulaire d'inscription du catalogue, en plus du contact.
    inscription_ici: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    # Place payée par l'organisateur, toujours signalée comme telle.
    mise_en_avant_jusqu_au: Mapped[date | None] = mapped_column(Date)

    # Un employeur, sans diplôme : son compte et son nom. Vides pour un membre ou l'équipe.
    depose_par: Mapped[UUID | None] = mapped_column(Uuid, index=True)
    depose_par_nom: Mapped[str] = mapped_column(
        String(120), nullable=False, default="", server_default=""
    )
    rappel_envoye_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    auteur: Mapped[Profil | None] = relationship(lazy="raise")


class Favori(Base):
    """Une annonce gardée de côté par un membre."""

    __tablename__ = "favoris"

    profil_id: Mapped[UUID] = mapped_column(
        ForeignKey("profils.id", ondelete="CASCADE"), primary_key=True
    )
    annonce_id: Mapped[UUID] = mapped_column(
        ForeignKey("annonces.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Inscrit(IdMixin, Base):
    """Une personne qui demande sa place à une formation du catalogue, sans compte. Lue par
    l'organisateur et la gestion ; effacée quelques semaines après la formation."""

    __tablename__ = "inscrits"
    __table_args__ = (UniqueConstraint("annonce_id", "telephone", name="uq_inscrits_annonce"),)

    annonce_id: Mapped[UUID] = mapped_column(
        ForeignKey("annonces.id", ondelete="CASCADE"), nullable=False
    )
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    telephone: Mapped[str] = mapped_column(String(20), nullable=False)
    precision: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Message(IdMixin, HorodatageMixin, Base):
    """Le canal privé : des discussions, chacune avec ses réponses (un seul niveau). Un message ne
    se modifie pas ; retiré, son texte disparaît."""

    __tablename__ = "messages"
    __table_args__ = (CheckConstraint(f"salon IN ('', {_valeurs(Metier)})", name="salon_valide"),)

    # Vide : écrit par l'équipe.
    auteur_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("profils.id", ondelete="CASCADE"), index=True
    )
    texte: Mapped[str] = mapped_column(Text, nullable=False)
    retire_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    signale: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    sujet: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    # Un métier ; vide : pour tous. Un rangement, pas une barrière : tout membre lit tout.
    salon: Mapped[str] = mapped_column(String(20), nullable=False, default="", server_default="")
    reponse_a: Mapped[UUID | None] = mapped_column(
        ForeignKey("messages.id", ondelete="SET NULL"), index=True
    )
    # Le dernier message de la discussion (UUID v7, donc dans l'ordre du temps) : une réponse
    # fait remonter la discussion.
    dernier_id: Mapped[UUID] = mapped_column(Uuid, index=True, nullable=False)

    auteur: Mapped[Profil | None] = relationship(lazy="raise")


class Groupe(IdMixin, HorodatageMixin, Base):
    """Un groupe d'entraide anonyme. Qui l'a proposé n'est pas gardé."""

    __tablename__ = "groupes"
    __table_args__ = (
        CheckConstraint(f"statut IN ({_valeurs(StatutGroupe)})", name="statut_valide"),
    )

    nom: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    statut: Mapped[str] = mapped_column(String(20), nullable=False)


class MessageGroupe(IdMixin, HorodatageMixin, Base):
    """Une question ou une réponse. Aucun lien vers la fiche : voir professionnels.anonymat."""

    __tablename__ = "messages_groupes"
    __table_args__ = (
        CheckConstraint(f"metier IN ('', {_valeurs(Metier)})", name="metier_valide"),
        CheckConstraint("rang >= 0", name="rang_positif"),
    )

    groupe_id: Mapped[UUID] = mapped_column(
        ForeignKey("groupes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # Vide : l'équipe, ou une personne qui a effacé ses données.
    empreinte: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    equipe: Mapped[bool] = mapped_column(nullable=False, default=False)
    # Son numéro dans cette discussion seulement : 1 pour qui l'a ouverte, 0 pour l'équipe. Il
    # change d'une discussion à l'autre, pour qu'on ne suive personne.
    rang: Mapped[int] = mapped_column(Integer, nullable=False)
    # Montré si la personne l'a voulu, et si assez de membres l'exercent.
    metier: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    sujet: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    texte: Mapped[str] = mapped_column(Text, nullable=False)
    reponse_a: Mapped[UUID | None] = mapped_column(
        ForeignKey("messages_groupes.id", ondelete="CASCADE"), index=True
    )
    dernier_id: Mapped[UUID] = mapped_column(Uuid, index=True, nullable=False)
    retire_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Caché aux membres en attendant un modérateur.
    masque: Mapped[bool] = mapped_column(nullable=False, default=False)

    signalements: Mapped[list["SignalementGroupe"]] = relationship(
        lazy="raise", cascade="all, delete-orphan", passive_deletes=True
    )


class SignalementGroupe(IdMixin, Base):
    """Effacé dès qu'un modérateur a décidé."""

    __tablename__ = "signalements_groupes"
    __table_args__ = (
        UniqueConstraint("message_id", "empreinte", name="uq_signalements_groupes_message"),
        CheckConstraint(f"motif IN ({_valeurs(MotifSignalement)})", name="motif_valide"),
    )

    message_id: Mapped[UUID] = mapped_column(
        ForeignKey("messages_groupes.id", ondelete="CASCADE"), nullable=False
    )
    empreinte: Mapped[str] = mapped_column(String(64), nullable=False)
    motif: Mapped[str] = mapped_column(String(20), nullable=False)


class ExclusionGroupe(IdMixin, HorodatageMixin, Base):
    """Une personne qui ne peut plus écrire dans les groupes. Les modérateurs voient le motif et la
    durée, jamais qui."""

    __tablename__ = "exclusions_groupes"

    empreinte: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    motif: Mapped[str] = mapped_column(String(300), nullable=False)
    jusqu_au: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # vide : sans fin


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
    # Un employeur sans diplôme dépose lui-même ses offres. Fermé tant que le juriste n'a pas
    # confirmé que relayer des offres d'emploi est permis.
    employeurs_ouverts: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    # Quels diplômes accepter, quand appeler l'école : montrée aux modérateurs à chaque demande.
    regle_verification: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )


class MembreEquipe(IdMixin, HorodatageMixin, Base):
    """Qui porte un rôle de l'équipe : une copie de Comptes, où vit le droit, tenue à jour par
    professionnels.effectif."""

    __tablename__ = "membres_equipe"
    __table_args__ = (
        UniqueConstraint("compte_id", "role", name="uq_membres_equipe_role"),
        CheckConstraint(f"role IN ({_valeurs(RoleMembre)})", name="role_valide"),
    )

    compte_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    telephone: Mapped[str] = mapped_column(String(20), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False)


class DemandePublication(DemandePublicationMixin, Base):
    """Une mise en ligne qui attend l'accord de la direction (socle.publication)."""


class JournalAudit(JournalAuditMixin, Base):
    __tablename__ = "journal_audit"


class CompteurLimite(LimiteDebitMixin, Base):
    __tablename__ = "limites_debit"
