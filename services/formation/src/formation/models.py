"""Promotions, inscriptions, séries de questions (exercices et quiz), tentatives, exposés,
questions proposées par les étudiants, révision, packs payants et abonnements d'écoles.

Aucune donnée de santé : les questions portent sur des cours, jamais sur une personne.
"""

from datetime import date, datetime
from enum import StrEnum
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
    LargeBinary,
    MetaData,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from socle.audit import JournalAuditMixin
from socle.db import CONVENTION_NOMMAGE, HorodatageMixin, IdMixin
from socle.limites import LimiteDebitMixin
from socle.publication import DemandePublicationMixin


class StatutInscription(StrEnum):
    EN_ATTENTE = "en_attente"
    ACCEPTEE = "acceptee"
    REFUSEE = "refusee"


class GenrePromotion(StrEnum):
    CLASSE = "classe"  # entrée par un code, acceptée par l'équipe
    PACK = "pack"  # entrée par un paiement, pour une durée
    COMMUNAUTE = "communaute"  # les staffs d'une année, ouverts aux étudiants de toutes les écoles


class MoyenPaiement(StrEnum):
    ORANGE_MONEY = "orange_money"
    MOOV_MONEY = "moov_money"
    WAVE = "wave"
    ESPECES = "especes"
    VIREMENT = "virement"
    OFFERT = "offert"


class TypeSerie(StrEnum):
    EXERCICE = "exercice"  # sans chronomètre, corrigé question par question
    QUIZ = "quiz"  # chronométré, une tentative, corrigé et classé après la fermeture
    # Temps compté pour l'ensemble : on passe d'une question à l'autre et on change d'avis.
    EXAMEN = "examen"


class StatutSerie(StrEnum):
    BROUILLON = "brouillon"
    RELUE = "relue"
    PUBLIEE = "publiee"


class StatutProposition(StrEnum):
    EN_ATTENTE = "en_attente"
    RETENUE = "retenue"
    REFUSEE = "refusee"


class StatutDeclaration(StrEnum):
    EN_ATTENTE = "en_attente"
    CONFIRMEE = "confirmee"
    REFUSEE = "refusee"


class StatutFiche(StrEnum):
    BROUILLON = "brouillon"
    RELUE = "relue"
    PUBLIEE = "publiee"


class GenreStaff(StrEnum):
    EXPOSE = "expose"  # exposé, questions, exercice, correction
    EXERCICE = "exercice"  # un exercice proposé par un étudiant, qui anime la correction


class StatutStaff(StrEnum):
    PROPOSE = "propose"
    A_CORRIGER = "a_corriger"
    RETENU = "retenu"
    REFUSE = "refuse"
    ANNULE = "annule"
    TERMINE = "termine"


class StatutQuestions(StrEnum):
    ABSENTES = "absentes"
    A_RELIRE = "a_relire"
    A_CORRIGER = "a_corriger"
    RELUES = "relues"


class Etape(StrEnum):
    """Où en est la séance dans le groupe Telegram (voir formation.conduite)."""

    ATTENTE = "attente"
    ANNONCE = "annonce"
    EXPOSE = "expose"
    QUESTIONS = "questions"
    EXERCICE = "exercice"
    CORRECTION = "correction"
    ARRET = "arret"  # demandé par l'équipe : la fin suit
    FINIE = "finie"


class RoleMembre(StrEnum):
    GESTION = "formation:admin"
    RELECTURE = "formation:relecteur"


def _valeurs(enumeration: type[StrEnum]) -> str:
    return ", ".join(f"'{v.value}'" for v in enumeration)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=CONVENTION_NOMMAGE)


class Abonnement(IdMixin, HorodatageMixin, Base):
    """Une école paie pour ses étudiants : un nombre de places, jusqu'à une date (incluse). Passé
    cette date, ses classes sont en pause ; rien n'est effacé."""

    __tablename__ = "abonnements"
    __table_args__ = (
        CheckConstraint("places > 0", name="places_positives"),
        CheckConstraint("prix_par_etudiant_fcfa >= 0", name="prix_valide"),
    )

    ecole: Mapped[str] = mapped_column(String(160), nullable=False)
    places: Mapped[int] = mapped_column(Integer, nullable=False)
    prix_par_etudiant_fcfa: Mapped[int] = mapped_column(Integer, nullable=False)
    fin: Mapped[date] = mapped_column(Date, nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    # Code d'une seule personne : il s'efface quand elle l'a entré.
    code_responsable: Mapped[str | None] = mapped_column(String(12), unique=True)


class Responsable(IdMixin, HorodatageMixin, Base):
    """La personne que l'école désigne : elle lit la progression des classes abonnées."""

    __tablename__ = "responsables"
    __table_args__ = (
        UniqueConstraint("abonnement_id", "compte_id", name="uq_responsables_personne"),
    )

    abonnement_id: Mapped[UUID] = mapped_column(
        ForeignKey("abonnements.id", ondelete="CASCADE"), nullable=False
    )
    compte_id: Mapped[UUID] = mapped_column(Uuid, index=True, nullable=False)
    nom: Mapped[str] = mapped_column(String(120), nullable=False)


class Promotion(IdMixin, HorodatageMixin, Base):
    """Une classe d'une école, ou un pack vendu à qui le veut. Le code d'invitation d'une classe
    ne suffit pas : l'équipe accepte chaque inscription. Un pack s'ouvre avec un paiement."""

    __tablename__ = "promotions"
    __table_args__ = (
        CheckConstraint("annee BETWEEN 1 AND 3", name="annee_valide"),
        CheckConstraint(f"genre IN ({_valeurs(GenrePromotion)})", name="genre_valide"),
        CheckConstraint(
            "genre <> 'pack' OR (titre <> '' AND prix_fcfa IS NOT NULL AND prix_fcfa >= 0 "
            "AND duree_jours IS NOT NULL AND duree_jours > 0 AND abonnement_id IS NULL)",
            name="pack_complet",
        ),
    )

    genre: Mapped[str] = mapped_column(
        String(20), nullable=False, default=GenrePromotion.CLASSE, server_default="classe"
    )

    ecole: Mapped[str] = mapped_column(String(160), nullable=False)
    filiere: Mapped[str] = mapped_column(String(120), nullable=False)
    annee: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    classe: Mapped[str] = mapped_column(String(60), nullable=False, default="", server_default="")
    code: Mapped[str] = mapped_column(String(12), unique=True, nullable=False)
    lien_telegram: Mapped[str] = mapped_column(
        String(200), nullable=False, default="", server_default=""
    )
    # Classe : les inscriptions sont ouvertes. Pack : il est en vente.
    est_ouverte: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())
    abonnement_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("abonnements.id", ondelete="RESTRICT"), index=True
    )
    # Fin d'année : la classe quitte la liste de l'équipe, ses étudiants peuvent encore réviser.
    archivee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Pour un pack seulement.
    titre: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    prix_fcfa: Mapped[int | None] = mapped_column(Integer)
    duree_jours: Mapped[int | None] = mapped_column(Integer)
    comment_payer: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    # Jours offerts à chacun des deux quand un filleul paie. 0 : pas de parrainage.
    jours_parrainage: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default="0"
    )

    abonnement: Mapped[Abonnement | None] = relationship(lazy="raise")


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
    # Communauté : l'école et la filière dites par l'étudiant. Vides ailleurs.
    ecole: Mapped[str] = mapped_column(String(160), nullable=False, default="", server_default="")
    filiere: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    statut: Mapped[str] = mapped_column(
        String(20), nullable=False, default=StatutInscription.EN_ATTENTE
    )
    # Pack : l'accès payé court jusque-là. Vide pour une classe.
    expire_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notice_version: Mapped[str] = mapped_column(String(20), nullable=False)
    notice_acceptee_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Pack payant : les conditions de vente lues avant la demande.
    conditions_acceptees_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Dernière réponse envoyée : sert à relancer doucement les absents, sauf s'ils ont dit non.
    active_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    relances: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())
    # Pack : le code que l'étudiant donne à un ami, et qui l'a invité.
    code_parrain: Mapped[str | None] = mapped_column(String(12), unique=True)
    parrain_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("inscriptions.id", ondelete="SET NULL"), index=True
    )
    parrainage_compte_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    promotion: Mapped[Promotion] = relationship(lazy="raise")

    @property
    def matricule(self) -> str | None:
        """Donné une fois l'inscription acceptée : « YS-26-0001 »."""
        if self.statut != StatutInscription.ACCEPTEE:
            return None
        return f"YS-{self.cree_le:%y}-{self.numero:04d}"


class Paiement(IdMixin, Base):
    """Un versement reçu et noté par l'équipe, pour un pack ou pour un abonnement. Il reste, sans
    le nom, quand l'étudiant efface ses données : c'est une pièce de la comptabilité."""

    __tablename__ = "paiements"
    __table_args__ = (
        CheckConstraint(f"moyen IN ({_valeurs(MoyenPaiement)})", name="moyen_valide"),
        CheckConstraint(
            "(moyen = 'offert' AND montant_fcfa = 0) OR (moyen <> 'offert' AND montant_fcfa > 0)",
            name="montant_valide",
        ),
        # Le même reçu mobile money ne sert pas deux fois.
        Index(
            "uq_paiements_reference",
            "moyen",
            "reference",
            unique=True,
            postgresql_where=text("reference <> '' AND annule_le IS NULL"),
        ),
    )

    inscription_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("inscriptions.id", ondelete="SET NULL"), index=True
    )
    abonnement_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("abonnements.id", ondelete="RESTRICT"), index=True
    )
    promotion_id: Mapped[UUID | None] = mapped_column(  # le pack payé
        ForeignKey("promotions.id", ondelete="SET NULL"), index=True
    )
    montant_fcfa: Mapped[int] = mapped_column(Integer, nullable=False)
    moyen: Mapped[str] = mapped_column(String(20), nullable=False)
    reference: Mapped[str] = mapped_column(
        String(80), nullable=False, default="", server_default=""
    )
    jours: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    enregistre_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    annule_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DeclarationPaiement(IdMixin, Base):
    """« J'ai payé » : l'étudiant donne la référence de son envoi ; l'équipe la compare à l'argent
    reçu, puis confirme. Rien ne s'ouvre avant."""

    __tablename__ = "declarations_paiement"
    __table_args__ = (
        CheckConstraint(f"moyen IN ({_valeurs(MoyenPaiement)})", name="moyen_valide"),
        CheckConstraint(f"statut IN ({_valeurs(StatutDeclaration)})", name="statut_valide"),
        Index(
            "uq_declarations_paiement_en_attente",
            "inscription_id",
            unique=True,
            postgresql_where=text("statut = 'en_attente'"),
        ),
    )

    inscription_id: Mapped[UUID] = mapped_column(
        ForeignKey("inscriptions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    moyen: Mapped[str] = mapped_column(String(20), nullable=False)
    reference: Mapped[str] = mapped_column(String(80), nullable=False)
    statut: Mapped[str] = mapped_column(
        String(20), nullable=False, default=StatutDeclaration.EN_ATTENTE
    )
    motif: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")
    declaree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    inscription: Mapped[Inscription] = relationship(lazy="raise")


class Facture(IdMixin, Base):
    """Une facture remise à une école : son numéro et ses montants ne changent plus, même si
    l'abonnement est modifié ensuite."""

    __tablename__ = "factures"
    __table_args__ = (UniqueConstraint("annee", "rang", name="uq_factures_numero"),)

    abonnement_id: Mapped[UUID] = mapped_column(
        ForeignKey("abonnements.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    annee: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    rang: Mapped[int] = mapped_column(Integer, nullable=False)
    emise_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    emetteur: Mapped[str] = mapped_column(Text, nullable=False)
    ecole: Mapped[str] = mapped_column(String(160), nullable=False)
    places: Mapped[int] = mapped_column(Integer, nullable=False)
    prix_par_etudiant_fcfa: Mapped[int] = mapped_column(Integer, nullable=False)
    fin: Mapped[date] = mapped_column(Date, nullable=False)

    @property
    def numero(self) -> str:
        return f"YSF-{self.annee}-{self.rang:04d}"


class Media(IdMixin, Base):
    """Une image de question ou une explication parlée, réduites et sans métadonnée. Elles restent
    dans la base : quelques dizaines de kilo-octets chacune, sauvegardées avec le reste."""

    __tablename__ = "medias"

    type_mime: Mapped[str] = mapped_column(String(40), nullable=False)
    contenu: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Fiche(IdMixin, HorodatageMixin, Base):
    """Une fiche de cours courte. Comme les questions, elle ne paraît qu'une fois relue."""

    __tablename__ = "fiches"
    __table_args__ = (
        CheckConstraint(f"statut IN ({_valeurs(StatutFiche)})", name="statut_valide"),
    )

    promotion_id: Mapped[UUID] = mapped_column(
        ForeignKey("promotions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    titre: Mapped[str] = mapped_column(String(160), nullable=False)
    contenu: Mapped[str] = mapped_column(Text, nullable=False)
    statut: Mapped[str] = mapped_column(String(20), nullable=False, default=StatutFiche.BROUILLON)
    remarque: Mapped[str] = mapped_column(
        String(500), nullable=False, default="", server_default=""
    )
    relue_par: Mapped[str] = mapped_column(
        String(120), nullable=False, default="", server_default=""
    )
    relue_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Serie(IdMixin, HorodatageMixin, Base):
    """Une série de questions pour une promotion : exercice, quiz ou examen blanc."""

    __tablename__ = "series"
    __table_args__ = (
        CheckConstraint(f"type IN ({_valeurs(TypeSerie)})", name="type_valide"),
        CheckConstraint(f"statut IN ({_valeurs(StatutSerie)})", name="statut_valide"),
        CheckConstraint(
            "type <> 'quiz' OR (secondes_par_question IS NOT NULL AND ferme_le IS NOT NULL)",
            name="quiz_chronometre",
        ),
        CheckConstraint("type <> 'examen' OR duree_minutes IS NOT NULL", name="examen_chronometre"),
        CheckConstraint(
            "duree_minutes IS NULL OR duree_minutes BETWEEN 5 AND 300", name="duree_valide"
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
    duree_minutes: Mapped[int | None] = mapped_column(SmallInteger)  # examen blanc
    # Pack : un extrait, ouvert à qui n'a pas encore payé.
    est_libre: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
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
    # Pour la retrouver dans la réserve : « paludisme ».
    theme: Mapped[str] = mapped_column(String(80), nullable=False, default="", server_default="")
    # Cas pratique : les questions voisines qui ont le même texte en sont les étapes.
    cas: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    image_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("medias.id", ondelete="SET NULL"), index=True
    )
    image_description: Mapped[str] = mapped_column(
        String(300), nullable=False, default="", server_default=""
    )
    audio_id: Mapped[UUID | None] = mapped_column(  # l'explication dite en français
        ForeignKey("medias.id", ondelete="SET NULL"), index=True
    )
    audio_bambara_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("medias.id", ondelete="SET NULL"), index=True
    )
    fiche_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("fiches.id", ondelete="SET NULL"), index=True
    )
    # Ce que le professionnel de santé demande de corriger, sur un brouillon.
    remarque: Mapped[str] = mapped_column(
        String(500), nullable=False, default="", server_default=""
    )
    # Retirée après publication : elle ne se pose plus et ne compte plus dans aucune note.
    retiree_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    motif_retrait: Mapped[str] = mapped_column(
        String(300), nullable=False, default="", server_default=""
    )

    fiche: Mapped[Fiche | None] = relationship(lazy="raise")


class Tentative(IdMixin, Base):
    """Une seule par étudiant et par série ; un exercice, ou un examen blanc sans fermeture, peut
    être recommencé (elle est refaite)."""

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
    # Gardé quand la série est refaite. Vide tant qu'aucun passage n'est terminé.
    meilleur_score: Mapped[int | None] = mapped_column(Integer)
    duree_ms: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    # Faite sans réseau : le même envoi reçu deux fois ne compte qu'une fois.
    envoi_id: Mapped[UUID | None] = mapped_column(Uuid)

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


class Revision(Base):
    """Où en est un étudiant avec une question : chaque bonne réponse l'éloigne, une erreur la
    ramène vite (voir formation.revision)."""

    __tablename__ = "revisions"

    inscription_id: Mapped[UUID] = mapped_column(
        ForeignKey("inscriptions.id", ondelete="CASCADE"), primary_key=True
    )
    question_id: Mapped[UUID] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    palier: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    revoir_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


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
    __table_args__ = (
        CheckConstraint("note IS NULL OR note BETWEEN 0 AND 20", name="note_sur_vingt"),
    )

    expose_id: Mapped[UUID] = mapped_column(
        ForeignKey("exposes.id", ondelete="CASCADE"), primary_key=True
    )
    inscription_id: Mapped[UUID] = mapped_column(
        ForeignKey("inscriptions.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    # À chacun la sienne ; vide, la note de l'exposé vaut pour lui.
    note: Mapped[int | None] = mapped_column(SmallInteger)
    appreciation: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")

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


class Groupe(Base):
    """Un groupe Telegram tenu par le bot. Avec une promotion : ses staffs s'y passent. Sans : c'est
    une entrée (la communauté), où l'on annonce et d'où l'on s'inscrit."""

    __tablename__ = "groupes"

    # L'identifiant donné par Comptes, seul à connaître le numéro Telegram du groupe.
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    promotion_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("promotions.id", ondelete="CASCADE"), unique=True
    )
    titre: Mapped[str] = mapped_column(String(160), nullable=False)
    relie_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CodeGroupe(Base):
    """Le code qui relie un groupe : il sert une fois, dans l'heure."""

    __tablename__ = "codes_groupe"

    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    promotion_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("promotions.id", ondelete="CASCADE")
    )
    expire_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Staff(IdMixin, HorodatageMixin, Base):
    """Un staff : la candidature d'un étudiant, sa préparation, puis la séance que le bot conduit
    dans le groupe. Retenu, un exposé a aussi sa fiche dans « exposes » : programme et note."""

    __tablename__ = "staffs"
    __table_args__ = (
        CheckConstraint(f"genre IN ({_valeurs(GenreStaff)})", name="genre_valide"),
        CheckConstraint(f"statut IN ({_valeurs(StatutStaff)})", name="statut_valide"),
        CheckConstraint(f"etape IN ({_valeurs(Etape)})", name="etape_valide"),
        CheckConstraint(
            f"statut_questions IN ({_valeurs(StatutQuestions)})", name="questions_valides"
        ),
        CheckConstraint(
            "statut NOT IN ('retenu', 'termine') OR prevu_le IS NOT NULL", name="date_fixee"
        ),
        Index("ix_staffs_a_conduire", "prevu_le", postgresql_where=text("statut = 'retenu'")),
    )

    promotion_id: Mapped[UUID] = mapped_column(
        ForeignKey("promotions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    auteur_id: Mapped[UUID] = mapped_column(
        ForeignKey("inscriptions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    genre: Mapped[str] = mapped_column(String(20), nullable=False, default=GenreStaff.EXPOSE)
    statut: Mapped[str] = mapped_column(String(20), nullable=False, default=StatutStaff.PROPOSE)
    sujet: Mapped[str] = mapped_column(String(160), nullable=False)
    plan: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)  # trois points
    motivation: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    disponibilites: Mapped[str] = mapped_column(
        String(300), nullable=False, default="", server_default=""
    )
    motif: Mapped[str] = mapped_column(String(500), nullable=False, default="", server_default="")
    decide_par: Mapped[UUID | None] = mapped_column(Uuid)  # prévenu si l'exposant ne répond pas

    prevu_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    support: Mapped[str] = mapped_column(String(500), nullable=False, default="", server_default="")
    # Comme formation.schemas.QuestionSaisie, avec une seule bonne réponse.
    questions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    statut_questions: Mapped[str] = mapped_column(
        String(20), nullable=False, default=StatutQuestions.ABSENTES
    )
    motif_questions: Mapped[str] = mapped_column(
        String(500), nullable=False, default="", server_default=""
    )
    relue_par: Mapped[str] = mapped_column(
        String(120), nullable=False, default="", server_default=""
    )
    relue_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    etape: Mapped[str] = mapped_column(String(20), nullable=False, default=Etape.ATTENTE)
    fin_etape_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Pendant l'exercice et la correction : la question en cours, à partir de 1.
    rang: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, server_default="0")
    annonce_id: Mapped[int | None] = mapped_column(Integer)  # le message épinglé, à détacher

    expose_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("exposes.id", ondelete="SET NULL"), unique=True
    )
    serie_id: Mapped[UUID | None] = mapped_column(  # l'exercice à refaire après la séance
        ForeignKey("series.id", ondelete="SET NULL")
    )

    promotion: Mapped[Promotion] = relationship(lazy="raise")
    expose: Mapped[Expose | None] = relationship(lazy="raise")
    exposants: Mapped[list["Exposant"]] = relationship(
        lazy="raise", cascade="all, delete-orphan", passive_deletes=True
    )


class Exposant(Base):
    __tablename__ = "exposants"

    staff_id: Mapped[UUID] = mapped_column(
        ForeignKey("staffs.id", ondelete="CASCADE"), primary_key=True
    )
    inscription_id: Mapped[UUID] = mapped_column(
        ForeignKey("inscriptions.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    confirme_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    inscription: Mapped[Inscription] = relationship(lazy="raise")


class Presence(Base):
    """« Je suis là », ou une réponse à l'exercice. Rien de ce qui s'écrit dans le groupe."""

    __tablename__ = "presences"

    staff_id: Mapped[UUID] = mapped_column(
        ForeignKey("staffs.id", ondelete="CASCADE"), primary_key=True
    )
    inscription_id: Mapped[UUID] = mapped_column(
        ForeignKey("inscriptions.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    arrivee_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ReponseStaff(Base):
    """La dernière réponse d'un étudiant à une question de l'exercice : elle se change tant que le
    temps n'est pas fini."""

    __tablename__ = "reponses_staff"

    staff_id: Mapped[UUID] = mapped_column(
        ForeignKey("staffs.id", ondelete="CASCADE"), primary_key=True
    )
    inscription_id: Mapped[UUID] = mapped_column(
        ForeignKey("inscriptions.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    rang: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    choix: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    correcte: Mapped[bool] = mapped_column(nullable=False)
    repondue_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RappelEnvoye(Base):
    """« fermeture:<série> », « expose:<exposé> » : un rappel ne part qu'une fois."""

    __tablename__ = "rappels_envoyes"

    cle: Mapped[str] = mapped_column(String(120), primary_key=True)
    envoye_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Activite(Base):
    """Les semaines (leur lundi) où un étudiant a travaillé : rien sur ce qu'il a fait. On y lit
    combien reviennent la troisième semaine."""

    __tablename__ = "activites"

    inscription_id: Mapped[UUID] = mapped_column(
        ForeignKey("inscriptions.id", ondelete="CASCADE"), primary_key=True
    )
    semaine: Mapped[date] = mapped_column(Date, primary_key=True, index=True)


class Reglages(Base):
    """Ce que l'équipe écrit elle-même, sans toucher au code. Une seule ligne."""

    __tablename__ = "reglages"
    __table_args__ = (CheckConstraint("id = 1", name="une_seule_ligne"),)

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False, default=1)
    # Page « Vos données ».
    responsable: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    contact: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    conservation: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    # Sans elles, aucun pack payant ne se met en vente.
    conditions_vente: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    # En tête des devis et des factures : nom, adresse, numéros officiels.
    emetteur: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    # Le programme des rappels écrit ici à chaque passage : arrêté, cela se voit.
    rappels_passes_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DemandePublication(DemandePublicationMixin, Base):
    """Une mise en ligne qui attend l'accord de la direction (socle.publication)."""


class JournalAudit(JournalAuditMixin, Base):
    __tablename__ = "journal_audit"


class CompteurLimite(LimiteDebitMixin, Base):
    __tablename__ = "limites_debit"
