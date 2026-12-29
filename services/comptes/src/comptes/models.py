from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    MetaData,
    String,
    UniqueConstraint,
    Uuid,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from socle.audit import JournalAuditMixin
from socle.db import CONVENTION_NOMMAGE, HorodatageMixin, IdMixin
from socle.limites import LimiteDebitMixin

TYPES_ORGANISATION = (
    "cscom",
    "csref",
    "hopital",
    "clinique",
    "cabinet",
    "pharmacie",
    "ecole",
    "ong",
    "entreprise",
    "administration",
    "autre",
)
ROLES_ORGANISATION = ("membre", "acheteur", "valideur", "gestionnaire")
LANGUES = ("fr", "bm")
OBJETS_CODE = ("mot_de_passe", "telegram", "numero")


def _liste_sql(valeurs: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in valeurs)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=CONVENTION_NOMMAGE)


class Utilisateur(IdMixin, HorodatageMixin, Base):
    __tablename__ = "utilisateurs"

    telephone: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    langue: Mapped[str] = mapped_column(String(8), nullable=False, default="fr")
    mot_de_passe_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    est_actif: Mapped[bool] = mapped_column(nullable=False, default=True)
    roles: Mapped[list[str]] = mapped_column(
        ARRAY(String(60)), nullable=False, default=list, server_default="{}"
    )
    # Ce que la direction laisse cette personne mettre en ligne sans son accord (codes de
    # socle.publication.GENRES) ; vide : tout attend. Lu dans le jeton par chaque outil.
    publications: Mapped[list[str]] = mapped_column(
        ARRAY(String(40)), nullable=False, default=list, server_default="{}"
    )
    echecs_connexion: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    verrouille_jusqua: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    derniere_connexion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Second facteur (application d'authentification, voir comptes.second_facteur) : le secret
    # partagé avec l'application, chiffré (comptes.coffre), la date d'activation (vide tant que
    # le premier code n'a pas été vérifié) et le dernier pas de temps accepté (un code ne sert
    # qu'une fois).
    second_facteur_secret: Mapped[str | None] = mapped_column(String(160))
    second_facteur_actif_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    second_facteur_pas: Mapped[int | None] = mapped_column()
    # Le numéro actuel appartient bien à la personne (voir comptes.numero). Vide : pas confirmé.
    telephone_verifie_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def telephone_verifie(self) -> bool:
        return self.telephone_verifie_le is not None

    @property
    def second_facteur_actif(self) -> bool:
        return self.second_facteur_actif_le is not None


class TacheEquipe(IdMixin, HorodatageMixin, Base):
    """Un travail confié par la direction à une personne de l'équipe."""

    __tablename__ = "taches_equipe"

    compte_id: Mapped[UUID] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    titre: Mapped[str] = mapped_column(String(160), nullable=False)
    details: Mapped[str] = mapped_column(
        String(1000), nullable=False, default="", server_default=""
    )
    echeance: Mapped[date | None] = mapped_column(Date)
    cree_par: Mapped[UUID | None] = mapped_column(Uuid)
    fait_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class JetonRafraichissement(IdMixin, Base):
    """Jeton de rafraîchissement : seule son empreinte SHA-256 est stockée."""

    __tablename__ = "jetons_rafraichissement"

    utilisateur_id: Mapped[UUID] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    empreinte: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    appareil: Mapped[str | None] = mapped_column(String(120))
    expire_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoque_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    remplace_par: Mapped[UUID | None] = mapped_column(Uuid)
    # La session a été ouverte avec le second facteur : ses jetons d'accès le disent.
    second_facteur: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Consentement(IdMixin, Base):
    """Consentement daté, par objet et par version du texte accepté."""

    __tablename__ = "consentements"

    utilisateur_id: Mapped[UUID] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    objet: Mapped[str] = mapped_column(String(60), nullable=False)
    version: Mapped[str] = mapped_column(String(20), nullable=False)
    accepte_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    retire_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Organisation(IdMixin, HorodatageMixin, Base):
    __tablename__ = "organisations"
    __table_args__ = (
        CheckConstraint(f"type IN ({_liste_sql(TYPES_ORGANISATION)})", name="type_valide"),
    )

    nom: Mapped[str] = mapped_column(String(200), nullable=False)
    type: Mapped[str] = mapped_column(String(30), nullable=False)
    telephone: Mapped[str | None] = mapped_column(String(20))
    adresse: Mapped[str | None] = mapped_column(String(300))
    commune: Mapped[str | None] = mapped_column(String(120))
    cree_par: Mapped[UUID | None] = mapped_column(Uuid)


class Adhesion(IdMixin, Base):
    __tablename__ = "adhesions"
    __table_args__ = (
        UniqueConstraint("organisation_id", "utilisateur_id", name="uq_adhesions_membre"),
        CheckConstraint(f"role IN ({_liste_sql(ROLES_ORGANISATION)})", name="role_valide"),
    )

    organisation_id: Mapped[UUID] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    utilisateur_id: Mapped[UUID] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class JournalAudit(JournalAuditMixin, Base):
    __tablename__ = "journal_audit"


class CompteurLimite(LimiteDebitMixin, Base):
    """Compteurs des limites de débit, partagés par les processus du service (socle.limites)."""

    __tablename__ = "limites_debit"


class CodeVerification(IdMixin, Base):
    """Code à usage unique : envoyé par SMS ou par Telegram (mot de passe oublié), ou glissé
    dans le lien qui relie un compte à Telegram. Seule son empreinte est gardée ; il expire vite
    et ne supporte que quelques essais."""

    __tablename__ = "codes_verification"
    __table_args__ = (
        CheckConstraint(f"objet IN ({_liste_sql(OBJETS_CODE)})", name="objet_valide"),
    )

    utilisateur_id: Mapped[UUID] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    objet: Mapped[str] = mapped_column(String(30), nullable=False)
    empreinte: Mapped[str] = mapped_column(String(64), nullable=False)
    # Objet « numero » : le numéro à confirmer, l'actuel ou le nouveau.
    telephone: Mapped[str | None] = mapped_column(String(20))
    essais: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    expire_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    utilise_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LiaisonTelegram(IdMixin, Base):
    """Le compte est relié à une conversation privée avec le bot Telegram : ses codes de
    connexion y arrivent, et les produits peuvent lui y écrire (rappels, annonces).

    Une conversation ne sert qu'un compte, un compte n'a qu'une conversation. Seuls le numéro de
    la conversation et le nom affiché par Telegram (pour que la personne reconnaisse le sien dans
    « Mon compte ») sont gardés."""

    __tablename__ = "liaisons_telegram"

    utilisateur_id: Mapped[UUID] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    chat_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    nom_telegram: Mapped[str] = mapped_column(String(120), nullable=False)
    # Le numéro de ce Telegram, donné par Telegram lui-même (« Partager mon numéro »). Il ouvre le
    # compte comme le numéro du compte : la personne se connecte avec l'un ou l'autre.
    telephone: Mapped[str | None] = mapped_column(String(20), unique=True)
    relie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AccesTelegram(IdMixin, Base):
    """Créer son compte, ou retrouver son mot de passe, par Telegram (comptes.acces). Le navigateur
    garde le jeton, le bot vérifie le numéro et donne le code : il faut les deux. Seules leurs
    empreintes sont gardées ; la ligne s'efface le lendemain (comptes.entretien)."""

    __tablename__ = "acces_telegram"

    jeton_empreinte: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    telephone: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    # La mini-app d'où vient la demande : le bot propose d'y revenir.
    espace: Mapped[str | None] = mapped_column(String(20))
    chat_id: Mapped[int | None] = mapped_column(BigInteger, index=True)
    nom_telegram: Mapped[str | None] = mapped_column(String(120))
    prouve_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Vrai : Telegram a donné ce numéro. Faux : ce Telegram était déjà relié au compte.
    par_contact: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    code_empreinte: Mapped[str | None] = mapped_column(String(64))
    essais: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    envois: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    expire_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    utilise_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class CompteEssai(IdMixin, Base):
    """Un compte de test du propriétaire (comptes.essai) : un par mode, sans aucun rôle."""

    __tablename__ = "comptes_essai"
    __table_args__ = (UniqueConstraint("proprietaire_id", "mode", name="uq_comptes_essai_mode"),)

    utilisateur_id: Mapped[UUID] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    proprietaire_id: Mapped[UUID] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="CASCADE"), nullable=False
    )
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MessageTelegram(IdMixin, Base):
    """Boîte d'envoi du bot : un message qu'un produit (Campagnes…) adresse à un compte relié.
    Le service comptes-telegram l'envoie, au rythme permis par Telegram, puis le garde quelques
    jours (comptes.entretien) pour savoir ce qui est parti."""

    __tablename__ = "messages_telegram"
    __table_args__ = (
        Index(
            "ix_messages_telegram_a_envoyer",
            "cree_le",
            postgresql_where=text("envoye_le IS NULL AND abandonne_le IS NULL"),
        ),
    )

    utilisateur_id: Mapped[UUID] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source: Mapped[str] = mapped_column(String(30), nullable=False)
    texte: Mapped[str] = mapped_column(String(4000), nullable=False)
    bouton: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True)
    )  # tel que Telegram l'attend
    essais: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    envoye_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    abandonne_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class GroupeTelegram(IdMixin, Base):
    """Un groupe qu'un produit fait tenir par le bot (comptes.groupes). Ni ses membres ni ses
    messages ne sont gardés ici."""

    __tablename__ = "groupes_telegram"

    chat_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    titre: Mapped[str] = mapped_column(String(160), nullable=False)
    source: Mapped[str] = mapped_column(String(30), nullable=False)
    # Groupe à sujets : celui où le groupe a été relié, seul où le bot écrit (sinon « Général »).
    sujet_id: Mapped[int | None] = mapped_column(BigInteger)
    # Les réglages du groupe, gardés le temps où le bot y ferme la parole.
    permissions: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    relie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MessageSms(IdMixin, Base):
    """Boîte d'envoi du relais SMS : le texte court d'un rappel, pour un compte qui n'est pas
    relié au bot. Le numéro n'est pas recopié : il est lu sur le compte au moment de l'envoi.
    Gardé sept jours (comptes.entretien), pour le plafond par jour et le bilan."""

    __tablename__ = "messages_sms"
    __table_args__ = (
        Index(
            "ix_messages_sms_a_envoyer",
            "cree_le",
            postgresql_where=text("envoye_le IS NULL AND abandonne_le IS NULL"),
        ),
    )

    utilisateur_id: Mapped[UUID] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source: Mapped[str] = mapped_column(String(30), nullable=False)
    texte: Mapped[str] = mapped_column(String(160), nullable=False)
    essais: Mapped[int] = mapped_column(nullable=False, default=0, server_default="0")
    envoye_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    abandonne_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Conversation(IdMixin, Base):
    """Un visiteur écrit à l'équipe depuis un site, avec ou sans compte (routes/messages.py).
    Effacée quelques semaines après le dernier message (comptes.entretien)."""

    __tablename__ = "conversations"
    __table_args__ = (
        CheckConstraint(
            "sujet IN ('question', 'commande', 'campagne', 'compte', 'probleme', 'autre')",
            name="sujet_valide",
        ),
    )

    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    # Donné seulement si la personne veut être rappelée.
    telephone: Mapped[str | None] = mapped_column(String(20))
    sujet: Mapped[str] = mapped_column(String(20), nullable=False)
    # Empreinte de la clé remise au navigateur : elle seule, ou le compte, rouvre la conversation.
    cle_empreinte: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    utilisateur_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("utilisateurs.id", ondelete="CASCADE"), index=True
    )
    # Le dernier mot vient du visiteur, et personne n'a encore répondu ni classé.
    a_traiter: Mapped[bool] = mapped_column(nullable=False)
    # Une réponse que le visiteur n'a pas encore ouverte.
    reponse_non_lue: Mapped[bool] = mapped_column(nullable=False)
    dernier_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True, nullable=False
    )
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MessageVisiteur(IdMixin, Base):
    """Un message d'une conversation. Effacé par l'équipe s'il parle de santé : le texte part."""

    __tablename__ = "messages_visiteurs"

    conversation_id: Mapped[UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # Qui a répondu, pour l'équipe seulement ; le visiteur lit « L'équipe ».
    equipe: Mapped[bool] = mapped_column(nullable=False)
    auteur_nom: Mapped[str] = mapped_column(String(120), nullable=False)
    texte: Mapped[str] = mapped_column(String(2000), nullable=False)
    efface: Mapped[bool] = mapped_column(nullable=False)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
