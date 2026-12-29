"""Campagnes de sensibilisation : cadrage, activités, contenus, annuaire de coordination,
missions, relevés digitaux, habilitations.

Aucune donnée de santé individuelle : ni statut, ni résultat de test, ni diagnostic, ni
traitement, ni personne sensibilisée nominative, y compris pour les bénévoles. Un profil décrit
quelqu'un qui tient une mission. Les personnes touchées ne sont que des nombres, et un nombre de
0 à 4 n'est jamais gardé : seulement « moins de 5 ».
"""

from datetime import date, datetime, time
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    Table,
    Time,
    UniqueConstraint,
    Uuid,
    false,
    func,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from campagnes.referentiel import (
    Autorisation,
    Calcul,
    CategorieFichier,
    Cycle,
    Ecriture,
    EspaceEvenement,
    Genre,
    GenreAffiche,
    GenreEvenement,
    GenreProposition,
    Gravite,
    Mode,
    ModeChoix,
    ModeCumul,
    NatureActivite,
    NaturePartenariat,
    NatureSignalement,
    Niveau,
    OuvertureAttestation,
    Phase,
    PosteBudget,
    Presence,
    Role,
    RoleLogo,
    Salon,
    SourceObjectif,
    StatutAction,
    StatutActivite,
    StatutContenu,
    StatutDemande,
    StatutEvenement,
    StatutMembre,
    StatutMission,
    StatutPartenariat,
    StatutPlan,
    StatutProposition,
    StatutReleve,
    StatutRisque,
    StatutSignalement,
    TypeDemande,
)
from socle.audit import JournalAuditMixin
from socle.db import CONVENTION_NOMMAGE, HorodatageMixin, IdMixin
from socle.limites import LimiteDebitMixin

TEXTE = 200  # tout texte libre : court, pour ne pas devenir un dossier
DESCRIPTION = 600
RECIT = 3000  # un rapport public, écrit par la direction pour être lu
NOM = 120


def _dans(colonne: str, valeurs: type[StrEnum]) -> str:
    return f"{colonne} IN ({', '.join(repr(v.value) for v in valeurs)})"


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=CONVENTION_NOMMAGE)


class Structure(IdMixin, HorodatageMixin, Base):
    """Organisation qui demande, accueille ou soutient une campagne. Le contact est celui de
    l'organisation, pas une fiche de personne."""

    __tablename__ = "structures"

    nom: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    type: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    region: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    commune: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    contact_nom: Mapped[str] = mapped_column(String(NOM), nullable=False, default="")
    contact_canal: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    # La règle de publication de l'organisation : sa direction publie seule (faux), ou ses
    # missions attendent l'accord du propriétaire (vrai).
    validation_proprietaire: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Campagne(IdMixin, HorodatageMixin, Base):
    __tablename__ = "campagnes"
    __table_args__ = (
        CheckConstraint(_dans("mode", Mode), name="mode_valide"),
        CheckConstraint(_dans("cycle", Cycle), name="cycle_valide"),
        CheckConstraint("fin_le IS NULL OR debut_le IS NULL OR fin_le >= debut_le", name="dates"),
        CheckConstraint(_dans("attestation_ouverture", OuvertureAttestation), name="ouverture"),
        CheckConstraint("attestation_jours_requis BETWEEN 1 AND 366", name="jours_requis"),
    )

    numero: Mapped[int] = mapped_column(Integer, Identity(start=101), unique=True, nullable=False)
    nom: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    theme: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    mode: Mapped[str] = mapped_column(String(10), nullable=False, default=Mode.MIXTE)
    structure_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("structures.id", ondelete="RESTRICT")
    )  # vide : campagne de l'organisation elle-même
    region: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    commune: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    lieux: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    public: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    taille_audience: Mapped[int | None] = mapped_column(Integer)
    langues: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    debut_le: Mapped[date | None] = mapped_column(Date)
    fin_le: Mapped[date | None] = mapped_column(Date)
    objectif: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    changement: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    canaux: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    # L'analyse de départ : ce que l'on sait avant de commencer, et d'où on le tient.
    constat: Mapped[str] = mapped_column(
        String(TEXTE), nullable=False, default="", server_default=""
    )
    sources_constat: Mapped[str] = mapped_column(
        String(TEXTE), nullable=False, default="", server_default=""
    )
    # L'évaluation finale : ce que l'on retient, ce que l'on fera ensuite.
    lecons: Mapped[str] = mapped_column(
        String(TEXTE), nullable=False, default="", server_default=""
    )
    suites: Mapped[str] = mapped_column(
        String(TEXTE), nullable=False, default="", server_default=""
    )
    evaluee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cycle: Mapped[str] = mapped_column(String(10), nullable=False, default=Cycle.BROUILLON)
    # Date de la dernière clôture : les vidéos de la campagne s'effacent un jour après
    # (`videos_jours_apres_cloture`). Remise à vide si la campagne est rouverte.
    cloturee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Validations consignées : l'accord lui-même se donne hors de l'outil, on en garde la trace.
    relecture_clinique_requise: Mapped[bool] = mapped_column(
        nullable=False, default=True, server_default=true()
    )
    validation_medicale: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    validation_direction: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    validation_structure: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    relecteur_clinique: Mapped[str] = mapped_column(String(NOM), nullable=False, default="")
    reference_validations: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    portail_partenaire: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    objectif_partenaire: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    # Ouvert : la campagne est proposée à qui demande un espace de bénévole (lien d'inscription).
    recrutement_ouvert: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    # Fin de conservation des données nominatives ; vide : fin de campagne + délai réglé.
    conservation_jusqu_au: Mapped[date | None] = mapped_column(Date)
    # Passé cette date, missions, relevés et accès de la campagne sont effacés
    # (campagnes.conservation). Le bilan, figé juste avant, reste : il n'a que des totaux.
    nominatif_efface_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    bilan_fige: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # L'identité de la campagne : ce qui la fait reconnaître sur ses pages et ses documents.
    slogan: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    # Le mot-dièse unique de la campagne, repris par le kit et proposé à chaque publication ; vide :
    # celui que le kit tire de son nom.
    mot_diese: Mapped[str] = mapped_column(
        String(60), nullable=False, default="", server_default=""
    )
    # « #1b6b45 » ; vide : la couleur de l'organisation. Toujours assez foncée pour un texte blanc.
    couleur: Mapped[str] = mapped_column(String(7), nullable=False, default="", server_default="")
    # Une image déposée dans les fichiers de la campagne. Sans clé étrangère : un fichier retiré
    # laisse simplement la campagne sans logo.
    logo_id: Mapped[UUID | None] = mapped_column(Uuid)
    # Qui signe les attestations des bénévoles, et à quel titre.
    signataire_nom: Mapped[str] = mapped_column(
        String(NOM), nullable=False, default="", server_default=""
    )
    signataire_fonction: Mapped[str] = mapped_column(
        String(100), nullable=False, default="", server_default=""
    )
    # La règle de l'attestation : combien de jours de participation il faut (1 : dès une première
    # mission tenue), et quand elle s'ouvre au téléchargement (`OuvertureAttestation`). En mode
    # manuel, `attestation_ouverte_le` dit depuis quand la coordination l'a ouverte.
    attestation_jours_requis: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=1, server_default="1"
    )
    attestation_ouverture: Mapped[str] = mapped_column(
        String(12),
        nullable=False,
        default=OuvertureAttestation.AUTOMATIQUE,
        server_default=OuvertureAttestation.AUTOMATIQUE.value,
    )
    attestation_ouverte_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Une campagne rémunérée (organisée par un partenaire ou par l'organisation) : ses bénévoles
    # se choisissent d'abord parmi ceux qui ont le plus de points. L'outil ne manie pas l'argent.
    remuneree: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    cree_par: Mapped[UUID | None] = mapped_column(Uuid)

    structure: Mapped[Structure | None] = relationship(lazy="raise")

    @property
    def reference(self) -> str:
        return f"CA-{self.numero}"


class Activite(IdMixin, HorodatageMixin, Base):
    """Activité de terrain : causerie, stand, séance. « observe » compte des participations, pas
    des personnes ; de 0 à 4, seul « observe_petit » est gardé."""

    __tablename__ = "activites"
    __table_args__ = (
        CheckConstraint(_dans("statut", StatutActivite), name="statut_valide"),
        CheckConstraint(_dans("nature", NatureActivite), name="nature_valide"),
        CheckConstraint(_dans("autorisation", Autorisation), name="autorisation_valide"),
        CheckConstraint("observe IS NULL OR observe >= 5", name="pas_de_petit_nombre"),
        CheckConstraint("NOT (observe_petit AND observe IS NOT NULL)", name="observe_coherent"),
        Index("ix_activites_campagne", "campagne_id", "jour"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    titre: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    # Séance avec le public, formation des bénévoles ou direct en ligne.
    nature: Mapped[str] = mapped_column(
        String(10), nullable=False, default=NatureActivite.TERRAIN, server_default="terrain"
    )
    jour: Mapped[date | None] = mapped_column(Date)
    heure_debut: Mapped[time | None] = mapped_column(Time)
    heure_fin: Mapped[time | None] = mapped_column(Time)
    lieu: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    # Ce que l'on y fera : lu dans le catalogue des missions, avant de s'inscrire.
    description: Mapped[str] = mapped_column(
        String(DESCRIPTION), nullable=False, default="", server_default=""
    )
    responsable: Mapped[str] = mapped_column(String(NOM), nullable=False, default="")
    prevu: Mapped[int | None] = mapped_column(Integer)
    # Combien de bénévoles peuvent s'inscrire d'eux-mêmes. Vide : l'équipe confie les missions.
    places: Mapped[int | None] = mapped_column(Integer)
    observe: Mapped[int | None] = mapped_column(Integer)
    observe_petit: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    preuve: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    statut: Mapped[str] = mapped_column(
        String(12), nullable=False, default=StatutActivite.A_PREPARER
    )
    partage_partenaire: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    # La préparation du lieu : son accord, le matériel à emporter, le repli si tout change.
    autorisation: Mapped[str] = mapped_column(
        String(12), nullable=False, default=Autorisation.SANS_OBJET, server_default="sans_objet"
    )
    materiel: Mapped[str] = mapped_column(
        String(TEXTE), nullable=False, default="", server_default=""
    )
    secours: Mapped[str] = mapped_column(
        String(TEXTE), nullable=False, default="", server_default=""
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Contenu(IdMixin, HorodatageMixin, Base):
    """Message de la campagne. Une offre digitale ne peut citer qu'une version validée : toute
    correction du texte crée une version, qui doit être validée de nouveau."""

    __tablename__ = "contenus"
    __table_args__ = (
        CheckConstraint(_dans("statut", StatutContenu), name="statut_valide"),
        Index("ix_contenus_campagne", "campagne_id"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    titre: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    format: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    canal: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    statut: Mapped[str] = mapped_column(String(10), nullable=False, default=StatutContenu.IDEE)
    texte_publication: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    # Les mots-clés et mots-dièse à publier avec le texte (« #ParlonsVIH #Bamako ») : ils font
    # partie du texte validé.
    mots_cles: Mapped[str] = mapped_column(
        String(TEXTE), nullable=False, default="", server_default=""
    )
    # Le kit de la publication, validé avec le texte : une légende adaptée par réseau
    # (« tiktok » → un texte plus court ; sans légende propre, le texte à publier), et les comptes
    # publics à identifier (« tous » → pour chaque réseau ; « tiktok » → pour celui-là seulement).
    legendes: Mapped[dict[str, str]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    comptes: Mapped[dict[str, list[str]]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    # Le lien du compte de la structure sur chaque réseau (sa page Facebook, sa chaîne
    # WhatsApp) : seuls les bénévoles de ce réseau le reçoivent.
    liens_comptes: Mapped[dict[str, str]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    # Lu dans le fichier des légendes du dossier du jour (D53) : chaque publication, avec sa
    # cible (« whatsapp:statut »), son titre (« Statut 1, le matin »), ses fichiers dans l'ordre
    # (identifiants), son texte à copier et ses consignes. Le bénévole qui prend un réseau et un
    # format ne voit que les siennes.
    publications: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    # Ce qui vaut pour tout un réseau (« Quand quelqu'un répond à votre statut… »).
    consignes_reseaux: Mapped[dict[str, str]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    lien: Mapped[str] = mapped_column(String(1500), nullable=False, default="")
    # Le calendrier des publications : le jour prévu, puis le jour de diffusion.
    prevu_le: Mapped[date | None] = mapped_column(Date)
    publie_le: Mapped[date | None] = mapped_column(Date)
    # Le pré-test : auprès de qui le message a été essayé, et ce qui a changé.
    pretest: Mapped[str] = mapped_column(
        String(TEXTE), nullable=False, default="", server_default=""
    )
    valide_direction: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    valide_medical: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    relecteur: Mapped[str] = mapped_column(String(NOM), nullable=False, default="")
    reference: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    version_approuvee: Mapped[int | None] = mapped_column(Integer)
    approuve_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approuve_par: Mapped[UUID | None] = mapped_column(Uuid)
    # La chaîne qui a mis ce contenu dans la Bibliothèque : une structure partenaire, ou vide
    # pour la chaîne de YASAL. Celui qui l'a déposé, ou le propriétaire, peut le retirer.
    structure_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("structures.id", ondelete="RESTRICT")
    )
    depose_par: Mapped[UUID | None] = mapped_column(Uuid)
    retire_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retire_par: Mapped[UUID | None] = mapped_column(Uuid)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Profil(IdMixin, HorodatageMixin, Base):
    """Fiche de coordination d'un bénévole : huit champs, pas un de plus.

    « efface_le » n'est pas un neuvième champ : il marque une fiche vidée à la demande de la
    personne alors qu'elle portait des missions. Ses missions restent, sans nom."""

    __tablename__ = "profils"
    __table_args__ = (
        CheckConstraint(_dans("statut_demande", StatutDemande), name="statut"),
        Index("ix_profils_telephone", "telephone"),
    )

    prenom: Mapped[str] = mapped_column(String(80), nullable=False)
    nom: Mapped[str] = mapped_column(String(80), nullable=False)
    telephone: Mapped[str] = mapped_column(String(20), nullable=False, default="")  # E.164
    zone: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    equipe: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    disponibilites: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    role: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    statut_demande: Mapped[str] = mapped_column(
        String(12), nullable=False, default=StatutDemande.EN_ATTENTE
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    cree_par: Mapped[UUID | None] = mapped_column(Uuid)
    efface_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


membres_campagnes = Table(
    "membres_campagnes",
    Base.metadata,
    Column("membre_id", ForeignKey("membres.id", ondelete="CASCADE"), primary_key=True),
    Column("campagne_id", ForeignKey("campagnes.id", ondelete="CASCADE"), primary_key=True),
)


class Membre(IdMixin, HorodatageMixin, Base):
    """Habilitation locale d'un compte YASAL : son rôle dans Campagnes et son périmètre. Le
    compte et sa connexion appartiennent au service Comptes."""

    __tablename__ = "membres"
    __table_args__ = (
        CheckConstraint(
            f"role IN ({', '.join(repr(r.value) for r in Role if r != Role.PROPRIETAIRE)})",
            name="role_local",
        ),
        CheckConstraint(_dans("statut", StatutMembre), name="statut_valide"),
        Index(
            "uq_membres_profil_actif",
            "profil_id",
            unique=True,
            postgresql_where=text("profil_id IS NOT NULL AND statut = 'actif'"),
        ),
    )

    compte_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, unique=True)
    nom: Mapped[str] = mapped_column(String(NOM), nullable=False, default="")
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    toutes_campagnes: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    structure_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("structures.id", ondelete="RESTRICT")
    )
    profil_id: Mapped[UUID | None] = mapped_column(ForeignKey("profils.id", ondelete="RESTRICT"))
    statut: Mapped[str] = mapped_column(String(8), nullable=False, default=StatutMembre.ACTIF)
    expire_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Direction seulement : les espaces donnés (`Espace`). Vide : tous.
    espaces: Mapped[list[str]] = mapped_column(
        ARRAY(String(16)), nullable=False, default=list, server_default="{}"
    )
    cree_par: Mapped[UUID | None] = mapped_column(Uuid)

    campagnes: Mapped[list[Campagne]] = relationship(secondary=membres_campagnes, lazy="raise")
    structure: Mapped[Structure | None] = relationship(lazy="raise")


class DemandeAcces(IdMixin, HorodatageMixin, Base):
    """Demande d'espace d'un compte. Elle ne donne aucun droit avant une décision ; l'accord à
    la notice est gardé avec la version et l'empreinte du texte lu."""

    __tablename__ = "demandes_acces"
    __table_args__ = (
        CheckConstraint(_dans("statut", StatutDemande), name="statut_valide"),
        CheckConstraint(_dans("type", TypeDemande), name="type_valide"),
        Index("ix_demandes_acces_statut", "statut", "modifie_le"),
        Index("ix_demandes_acces_campagne", "campagne_id"),
    )

    compte_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, unique=True)
    nom: Mapped[str] = mapped_column(String(NOM), nullable=False)
    type: Mapped[str] = mapped_column(String(12), nullable=False)
    localite: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    statut: Mapped[str] = mapped_column(
        String(12), nullable=False, default=StatutDemande.EN_ATTENTE
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    tentative: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    notice_version: Mapped[str] = mapped_column(String(40), nullable=False)
    notice_empreinte: Mapped[str] = mapped_column(String(64), nullable=False)
    consenti_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decide_par: Mapped[UUID | None] = mapped_column(Uuid)
    decide_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    note_decision: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    membre_id: Mapped[UUID | None] = mapped_column(ForeignKey("membres.id", ondelete="SET NULL"))
    # La campagne pour laquelle la personne se propose (recrutement ouvert).
    campagne_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("campagnes.id", ondelete="SET NULL")
    )
    # Le numéro du compte, lu dans son jeton à l'envoi : jamais saisi, il sert à rappeler la
    # personne avant de décider et à retrouver sa fiche dans l'annuaire.
    telephone: Mapped[str] = mapped_column(
        String(20), nullable=False, default="", server_default=""
    )
    # Ce que le bénévole propose pour sa fiche (prénom, nom, zone, disponibilités).
    fiche: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # Engagements pris à la demande (bénévole) : la charte lue, la majorité déclarée.
    charte_version: Mapped[str] = mapped_column(
        String(40), nullable=False, default="", server_default=""
    )
    charte_empreinte: Mapped[str] = mapped_column(
        String(64), nullable=False, default="", server_default=""
    )
    majorite_declaree: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )


class PlanDigital(IdMixin, HorodatageMixin, Base):
    """Une mission digitale publiée : les offres parmi lesquelles un bénévole choisit, pour un
    jour (`jour`) ou une longue durée (du `jour` au `fin`). Plusieurs missions peuvent couvrir le
    même jour."""

    __tablename__ = "plans_digitaux"
    __table_args__ = (
        CheckConstraint(_dans("statut", StatutPlan), name="statut_valide"),
        CheckConstraint(_dans("mode_choix", ModeChoix), name="mode_valide"),
        CheckConstraint("max_choix BETWEEN 1 AND 7", name="max_choix"),
        CheckConstraint(
            "ouvre_le IS NULL OR ferme_le IS NULL OR ferme_le > ouvre_le", name="programmation"
        ),
        CheckConstraint("fin IS NULL OR fin >= jour", name="duree"),
        Index("ix_plans_digitaux_campagne_jour", "campagne_id", "jour"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    jour: Mapped[date] = mapped_column(Date, nullable=False)
    # Le dernier jour d'une mission de longue durée ; vide : la mission dure un jour.
    fin: Mapped[date | None] = mapped_column(Date)
    mode_choix: Mapped[str] = mapped_column(String(8), nullable=False, default=ModeChoix.UNIQUE)
    max_choix: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    statut: Mapped[str] = mapped_column(String(10), nullable=False, default=StatutPlan.BROUILLON)
    # La programmation : un plan publié ne se montre aux bénévoles qu'à partir de « ouvre_le »,
    # et ne prend plus de choix à partir de « ferme_le ». Vides : dès la publication, et jusqu'à
    # 22 h son dernier jour (`vues.fermeture`).
    ouvre_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ferme_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # La fenêtre des rapports : un bénévole envoie sa preuve et ses compteurs jusqu'à cet
    # instant. Vide : 10 h le lendemain de son dernier jour (`vues.fin_des_rapports`).
    rapports_jusquau: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Qui l'a publiée (compte et rôle), puis qui a donné l'accord quand il en fallait un.
    auteur_id: Mapped[UUID | None] = mapped_column(Uuid)
    # La chaîne qui publie : une structure partenaire, ou vide pour la chaîne de YASAL.
    structure_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("structures.id", ondelete="RESTRICT")
    )
    auteur_role: Mapped[str] = mapped_column(
        String(24), nullable=False, default="", server_default=""
    )
    valide_par: Mapped[UUID | None] = mapped_column(Uuid)
    valide_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    offres: Mapped[list["OffreDigitale"]] = relationship(
        lazy="raise",
        order_by="OffreDigitale.position",
        back_populates="plan",
        cascade="all, delete-orphan",
    )


class OffreDigitale(IdMixin, Base):
    __tablename__ = "offres_digitales"
    __table_args__ = (
        UniqueConstraint("plan_id", "reseau", "format", name="uq_offres_digitales_reseau_format"),
    )

    plan_id: Mapped[UUID] = mapped_column(
        ForeignKey("plans_digitaux.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    titre: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    reseau: Mapped[str] = mapped_column(String(20), nullable=False)
    format: Mapped[str] = mapped_column(String(20), nullable=False)
    consignes: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    contenu_id: Mapped[UUID] = mapped_column(
        ForeignKey("contenus.id", ondelete="RESTRICT"), nullable=False
    )
    contenu_version: Mapped[int] = mapped_column(Integer, nullable=False)
    lien_ressource: Mapped[str] = mapped_column(String(1500), nullable=False, default="")

    plan: Mapped[PlanDigital] = relationship(lazy="raise", back_populates="offres")
    contenu: Mapped[Contenu] = relationship(lazy="raise")


class ObjectifDigital(IdMixin, Base):
    """Cible d'un compteur pour un réseau et un format : une hypothèse tant qu'elle n'est pas
    approuvée, jamais une promesse."""

    __tablename__ = "objectifs_digitaux"
    __table_args__ = (
        CheckConstraint(_dans("source", SourceObjectif), name="source_valide"),
        CheckConstraint("cible IS NULL OR cible >= 0", name="cible_positive"),
        UniqueConstraint("campagne_id", "reseau", "format", "mesure", name="uq_objectifs_digitaux"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    reseau: Mapped[str] = mapped_column(String(20), nullable=False)
    format: Mapped[str] = mapped_column(String(20), nullable=False)
    mesure: Mapped[str] = mapped_column(String(20), nullable=False)
    cible: Mapped[int | None] = mapped_column(BigInteger)
    source: Mapped[str] = mapped_column(
        String(10), nullable=False, default=SourceObjectif.HYPOTHESE
    )


class Affectation(IdMixin, HorodatageMixin, Base):
    """Mission d'un bénévole : présence à une activité (physique) ou offre digitale choisie.
    Aucun texte libre : ni note, ni commentaire."""

    __tablename__ = "affectations"
    __table_args__ = (
        CheckConstraint(_dans("genre", Genre), name="genre_valide"),
        CheckConstraint(_dans("statut", StatutMission), name="statut_valide"),
        CheckConstraint(_dans("presence", Presence), name="presence_valide"),
        CheckConstraint("reponse IN ('', 'acceptee', 'refusee')", name="reponse_valide"),
        CheckConstraint("heures IS NULL OR (heures >= 0 AND heures <= 24)", name="heures_valides"),
        CheckConstraint(
            "(genre = 'physique' AND activite_id IS NOT NULL AND offre_id IS NULL) OR "
            "(genre = 'digitale' AND offre_id IS NOT NULL AND plan_id IS NOT NULL)",
            name="rattachement",
        ),
        Index("ix_affectations_campagne", "campagne_id", "jour", "id"),
        Index("ix_affectations_profil", "profil_id", "campagne_id", "jour"),
        Index(
            "uq_affectations_offre",
            "campagne_id",
            "profil_id",
            "offre_id",
            unique=True,
            postgresql_where=text("genre = 'digitale'"),
        ),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    profil_id: Mapped[UUID] = mapped_column(
        ForeignKey("profils.id", ondelete="RESTRICT"), nullable=False
    )
    genre: Mapped[str] = mapped_column(String(8), nullable=False, default=Genre.PHYSIQUE)
    activite_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("activites.id", ondelete="RESTRICT")
    )
    plan_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("plans_digitaux.id", ondelete="RESTRICT")
    )
    offre_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("offres_digitales.id", ondelete="RESTRICT")
    )
    titre: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    jour: Mapped[date | None] = mapped_column(Date)
    heure_debut: Mapped[time | None] = mapped_column(Time)
    heure_fin: Mapped[time | None] = mapped_column(Time)
    referent: Mapped[str] = mapped_column(String(NOM), nullable=False, default="")
    statut: Mapped[str] = mapped_column(String(10), nullable=False, default=StatutMission.PROPOSEE)
    presence: Mapped[str] = mapped_column(String(12), nullable=False, default=Presence.A_CONFIRMER)
    heures: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    reponse: Mapped[str] = mapped_column(String(10), nullable=False, default="")
    repondu_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    cree_par: Mapped[UUID | None] = mapped_column(Uuid)

    profil: Mapped[Profil] = relationship(lazy="raise")
    activite: Mapped[Activite | None] = relationship(lazy="raise")
    offre: Mapped[OffreDigitale | None] = relationship(lazy="raise")
    releve: Mapped["ReleveDigital | None"] = relationship(
        lazy="raise", back_populates="affectation", uselist=False
    )


class ReleveDigital(IdMixin, Base):
    """Compteurs déclarés par le bénévole pour sa publication : cumulatifs, chaque relevé
    remplace le précédent. « approuve » garde la dernière version relue par la direction."""

    __tablename__ = "releves_digitaux"
    __table_args__ = (
        CheckConstraint(_dans("statut", StatutReleve), name="statut_valide"),
        CheckConstraint("observe_le >= publie_le", name="observation_apres_publication"),
        # Une publication ne compte qu'une fois dans une campagne.
        UniqueConstraint("campagne_id", "cle_publication", name="uq_releves_digitaux_publication"),
        Index("ix_releves_digitaux_campagne", "campagne_id", "statut", "soumis_le"),
    )

    affectation_id: Mapped[UUID] = mapped_column(
        ForeignKey("affectations.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    publie_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    observe_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    lien_publication: Mapped[str] = mapped_column(String(1500), nullable=False, default="")
    cle_publication: Mapped[str | None] = mapped_column(String(1500))
    mesures: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    # Quelques mots du bénévole sur sa publication, lus à la relecture : jamais un nom, jamais
    # une information de santé. Effacé avec le relevé à la fin de la conservation.
    compte_rendu: Mapped[str] = mapped_column(
        String(200), nullable=False, default="", server_default=""
    )
    # La capture d'écran jointe par le bénévole, en preuve de sa publication : une image
    # réencodée sans métadonnée, rangée avec les fichiers de la campagne sous ce nom
    # (`capture_id`.`capture_extension`), jamais servie par une adresse publique. Effacée du disque
    # par l'entretien de la nuit dès que le relevé n'existe plus.
    capture_id: Mapped[UUID | None] = mapped_column(Uuid)
    capture_extension: Mapped[str] = mapped_column(
        String(5), nullable=False, default="", server_default=""
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    statut: Mapped[str] = mapped_column(String(8), nullable=False, default=StatutReleve.SOUMIS)
    motif_revue: Mapped[str] = mapped_column(String(24), nullable=False, default="a_verifier")
    soumis_par: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    soumis_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    relu_par: Mapped[UUID | None] = mapped_column(Uuid)
    relu_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approuve: Mapped[dict[str, Any] | None] = mapped_column(JSONB)

    affectation: Mapped[Affectation] = relationship(lazy="raise", back_populates="releve")


class Signalement(IdMixin, HorodatageMixin, Base):
    """Un problème signalé par un bénévole : un danger, un comportement déplacé, un souci de
    matériel. Lu par le pilotage seul. Un texte court, jamais une information de santé ; il
    s'efface avec les données nominatives de la campagne."""

    __tablename__ = "signalements"
    __table_args__ = (
        CheckConstraint(_dans("nature", NatureSignalement), name="nature_valide"),
        CheckConstraint(_dans("statut", StatutSignalement), name="statut_valide"),
        Index("ix_signalements_campagne", "campagne_id", "statut"),
        Index("ix_signalements_auteur", "auteur_compte"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    # La fiche de qui signale ; vide si elle a été effacée depuis.
    profil_id: Mapped[UUID | None] = mapped_column(ForeignKey("profils.id", ondelete="SET NULL"))
    # Le compte de qui signale ; vide une fois que la personne a effacé ses données.
    auteur_compte: Mapped[UUID | None] = mapped_column(Uuid)
    activite_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("activites.id", ondelete="SET NULL")
    )
    nature: Mapped[str] = mapped_column(String(14), nullable=False)
    message: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    statut: Mapped[str] = mapped_column(
        String(10), nullable=False, default=StatutSignalement.OUVERT
    )
    reponse: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    traite_par: Mapped[UUID | None] = mapped_column(Uuid)
    traite_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Action(IdMixin, HorodatageMixin, Base):
    """Une action du plan de la campagne : qui, pour quand, après quoi, avec quelle preuve."""

    __tablename__ = "actions"
    __table_args__ = (
        CheckConstraint(_dans("phase", Phase), name="phase_valide"),
        CheckConstraint(_dans("statut", StatutAction), name="statut_valide"),
        CheckConstraint("depend_de IS NULL OR depend_de <> id", name="pas_d_elle_meme"),
        Index("ix_actions_campagne", "campagne_id", "position"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    titre: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    phase: Mapped[str] = mapped_column(String(16), nullable=False, default=Phase.MISE_EN_OEUVRE)
    responsable: Mapped[str] = mapped_column(String(NOM), nullable=False, default="")
    echeance: Mapped[date | None] = mapped_column(Date)
    statut: Mapped[str] = mapped_column(String(10), nullable=False, default=StatutAction.A_FAIRE)
    # L'action qui doit être faite avant celle-ci.
    depend_de: Mapped[UUID | None] = mapped_column(ForeignKey("actions.id", ondelete="SET NULL"))
    preuve: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    blocage: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Risque(IdMixin, HorodatageMixin, Base):
    """Ce qui peut empêcher la campagne, et la parade prévue."""

    __tablename__ = "risques"
    __table_args__ = (
        CheckConstraint(_dans("probabilite", Gravite), name="probabilite_valide"),
        CheckConstraint(_dans("gravite", Gravite), name="gravite_valide"),
        CheckConstraint(_dans("statut", StatutRisque), name="statut_valide"),
        Index("ix_risques_campagne", "campagne_id"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    titre: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    probabilite: Mapped[str] = mapped_column(String(8), nullable=False, default=Gravite.MOYENNE)
    gravite: Mapped[str] = mapped_column(String(8), nullable=False, default=Gravite.MOYENNE)
    parade: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    responsable: Mapped[str] = mapped_column(String(NOM), nullable=False, default="")
    statut: Mapped[str] = mapped_column(String(10), nullable=False, default=StatutRisque.OUVERT)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Indicateur(IdMixin, HorodatageMixin, Base):
    """Ce que la campagne mesure : une définition, une source, une cible, une valeur par
    semaine. Toujours un total, jamais une personne ; un indicateur qui compte des personnes ne
    garde pas un nombre de 0 à 4."""

    __tablename__ = "indicateurs"
    __table_args__ = (
        CheckConstraint(_dans("niveau", Niveau), name="niveau_valide"),
        CheckConstraint(_dans("calcul", Calcul), name="calcul_valide"),
        CheckConstraint(_dans("cumul", ModeCumul), name="cumul_valide"),
        CheckConstraint("cible IS NULL OR cible >= 0", name="cible_positive"),
        Index("ix_indicateurs_campagne", "campagne_id", "position"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    code: Mapped[str] = mapped_column(String(8), nullable=False, default="")
    libelle: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    definition: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    source: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    niveau: Mapped[str] = mapped_column(String(14), nullable=False, default=Niveau.REALISATIONS)
    calcul: Mapped[str] = mapped_column(String(24), nullable=False, default=Calcul.SAISIE)
    cumul: Mapped[str] = mapped_column(String(8), nullable=False, default=ModeCumul.SOMME)
    personnes: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    cible: Mapped[int | None] = mapped_column(BigInteger)
    # Montré aux partenaires de la campagne, en totaux, dans leur espace.
    partage_partenaire: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false()
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    valeurs: Mapped[list["ValeurIndicateur"]] = relationship(
        lazy="raise", order_by="ValeurIndicateur.semaine", cascade="all, delete-orphan"
    )


class ValeurIndicateur(IdMixin, Base):
    """La valeur d'un indicateur saisi, pour une semaine de la campagne (1 : celle du début)."""

    __tablename__ = "valeurs_indicateurs"
    __table_args__ = (
        CheckConstraint("semaine BETWEEN 0 AND 104", name="semaine_valide"),
        CheckConstraint("valeur IS NULL OR valeur >= 0", name="valeur_positive"),
        CheckConstraint("NOT (petit AND valeur IS NOT NULL)", name="valeur_coherente"),
        UniqueConstraint("indicateur_id", "semaine", name="uq_valeurs_indicateurs_semaine"),
    )

    indicateur_id: Mapped[UUID] = mapped_column(
        ForeignKey("indicateurs.id", ondelete="CASCADE"), nullable=False
    )
    semaine: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    valeur: Mapped[int | None] = mapped_column(BigInteger)
    petit: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    saisi_par: Mapped[UUID | None] = mapped_column(Uuid)
    saisi_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Fichier(IdMixin, HorodatageMixin, Base):
    """Un fichier de la campagne : support à diffuser, script, quiz, logo, preuve en totaux.

    Déposé par le pilotage seulement, jamais par un bénévole ni un partenaire. Rattaché à un
    contenu, il fait partie de sa version : il n'est remis qu'une fois cette version validée.
    Son empreinte dit que le fichier lu est bien celui qui a été déposé."""

    __tablename__ = "fichiers"
    __table_args__ = (
        CheckConstraint(_dans("categorie", CategorieFichier), name="categorie_valide"),
        CheckConstraint("taille > 0", name="taille_positive"),
        Index("ix_fichiers_campagne", "campagne_id"),
        Index("ix_fichiers_contenu", "contenu_id"),
        Index("ix_fichiers_miniature_de", "miniature_de"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    contenu_id: Mapped[UUID | None] = mapped_column(ForeignKey("contenus.id", ondelete="CASCADE"))
    categorie: Mapped[str] = mapped_column(
        String(14), nullable=False, default=CategorieFichier.SUPPORT
    )
    nom: Mapped[str] = mapped_column(String(160), nullable=False)
    type_mime: Mapped[str] = mapped_column(String(40), nullable=False)
    extension: Mapped[str] = mapped_column(String(5), nullable=False)
    taille: Mapped[int] = mapped_column(Integer, nullable=False)
    empreinte: Mapped[str] = mapped_column(String(64), nullable=False)
    pour_benevoles: Mapped[bool] = mapped_column(nullable=False, default=False)
    pour_partenaires: Mapped[bool] = mapped_column(nullable=False, default=False)
    depose_par: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # Les réseaux et formats pour lesquels ce support est fait (« tiktok:video »,
    # « instagram:reel ») ; vide : pour tous. Un bénévole reçoit la version de son réseau.
    cibles: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    # La miniature d'une vidéo est une image rangée à part : elle n'est pas listée seule, elle
    # suit sa vidéo (droits de lecture, effacement).
    miniature_de: Mapped[UUID | None] = mapped_column(ForeignKey("fichiers.id", ondelete="CASCADE"))
    # Les dimensions mesurées au dépôt (image ou vidéo, rotation comprise) : elles disent pour
    # quels réseaux le support est fait (vertical : TikTok, Reels, stories, statut WhatsApp).
    largeur: Mapped[int | None] = mapped_column(Integer)
    hauteur: Mapped[int | None] = mapped_column(Integer)
    # Le jour de publication prévu, lu dans le dossier déposé (« J16_Mer-16-dec ») ou choisi.
    jour: Mapped[date | None] = mapped_column(Date)


class LigneBudget(IdMixin, HorodatageMixin, Base):
    """Un poste du budget de la campagne, en FCFA : prévu, engagé, payé. L'outil ne touche pas
    à l'argent ; ce sont des montants déclarés par la direction."""

    __tablename__ = "lignes_budget"
    __table_args__ = (
        CheckConstraint(_dans("categorie", PosteBudget), name="categorie_valide"),
        CheckConstraint("prevu >= 0 AND engage >= 0 AND paye >= 0", name="montants_positifs"),
        Index("ix_lignes_budget_campagne", "campagne_id", "position"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    poste: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    categorie: Mapped[str] = mapped_column(String(16), nullable=False, default=PosteBudget.AUTRE)
    prevu: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    engage: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    paye: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    note: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Affiche(IdMixin, HorodatageMixin, Base):
    """Une publication de la page d'accueil, lisible sans compte. Son image est choisie pour être
    publique : elle vit ici, à part des fichiers déposés, qui n'ont jamais d'adresse publique."""

    __tablename__ = "affiches"
    __table_args__ = (
        CheckConstraint(_dans("genre", GenreAffiche), name="genre_valide"),
        CheckConstraint("jusqu_au IS NULL OR debut_le <= jusqu_au", name="dates_dans_l_ordre"),
    )

    genre: Mapped[str] = mapped_column(String(12), nullable=False)
    titre: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    texte: Mapped[str] = mapped_column(String(DESCRIPTION), nullable=False, default="")
    lien: Mapped[str] = mapped_column(String(1500), nullable=False, default="")
    libelle_lien: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    visible: Mapped[bool] = mapped_column(nullable=False, default=True)
    debut_le: Mapped[date] = mapped_column(Date, nullable=False)
    # Vide : reste à l'accueil jusqu'à ce qu'on la retire.
    jusqu_au: Mapped[date | None] = mapped_column(Date)
    # Réencodée en WebP, sans métadonnée ; lue seulement par la route qui la sert.
    image: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True, deferred_raiseload=True)
    # Change à chaque image : le navigateur peut garder l'ancienne adresse longtemps.
    image_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Evenement(IdMixin, HorodatageMixin, Base):
    """Un rendez-vous ouvert au public : webinaire, exposé, live. Il se cadre dans une campagne et
    n'est annoncé que si elle est prête. « participants » suit la règle des petits nombres."""

    __tablename__ = "evenements"
    __table_args__ = (
        CheckConstraint(_dans("espace", EspaceEvenement), name="espace_valide"),
        CheckConstraint(_dans("genre", GenreEvenement), name="genre_valide"),
        CheckConstraint(_dans("statut", StatutEvenement), name="statut_valide"),
        CheckConstraint("participants IS NULL OR participants >= 5", name="pas_de_petit_nombre"),
        CheckConstraint(
            "NOT (participants_petit AND participants IS NOT NULL)", name="participants_coherents"
        ),
        Index("ix_evenements_campagne", "campagne_id", "jour"),
        Index("ix_evenements_jour", "jour"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    espace: Mapped[str] = mapped_column(String(16), nullable=False)
    genre: Mapped[str] = mapped_column(String(12), nullable=False)
    titre: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    description: Mapped[str] = mapped_column(String(DESCRIPTION), nullable=False, default="")
    # Qui parle, et avec qui l'événement s'organise : lus par tous, avec l'accord de chacun.
    intervenant: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    partenaires: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    jour: Mapped[date] = mapped_column(Date, nullable=False)
    heure_debut: Mapped[time | None] = mapped_column(Time)
    heure_fin: Mapped[time | None] = mapped_column(Time)
    # Une salle, ou le nom de la page qui diffuse.
    lieu: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    # Pour rejoindre. Hors live, seules les personnes inscrites le reçoivent.
    lien: Mapped[str] = mapped_column(String(1500), nullable=False, default="")
    places: Mapped[int | None] = mapped_column(Integer)
    statut: Mapped[str] = mapped_column(
        String(12), nullable=False, default=StatutEvenement.BROUILLON
    )
    # Après : combien sont venus, ce qui s'est dit, où le revoir.
    participants: Mapped[int | None] = mapped_column(Integer)
    participants_petit: Mapped[bool] = mapped_column(nullable=False, default=False)
    compte_rendu: Mapped[str] = mapped_column(String(DESCRIPTION), nullable=False, default="")
    rediffusion: Mapped[str] = mapped_column(String(1500), nullable=False, default="")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class InscriptionEvenement(IdMixin, HorodatageMixin, Base):
    """Une personne inscrite à un événement : son compte et son nom, rien d'autre. S'efface trente
    jours après l'événement (campagnes.conservation)."""

    __tablename__ = "inscriptions_evenements"
    __table_args__ = (
        UniqueConstraint("evenement_id", "compte_id", name="uq_inscriptions_evenements"),
        Index("ix_inscriptions_evenements_compte", "compte_id"),
    )

    evenement_id: Mapped[UUID] = mapped_column(
        ForeignKey("evenements.id", ondelete="CASCADE"), nullable=False
    )
    compte_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    nom: Mapped[str] = mapped_column(String(NOM), nullable=False, default="")


class RapportPublic(IdMixin, HorodatageMixin, Base):
    """Le rapport d'une campagne, écrit pour être lu et réutilisé par tous. Ses chiffres sont figés
    à la publication : des totaux, jamais une personne."""

    __tablename__ = "rapports_publics"

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    titre: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    recit: Mapped[str] = mapped_column(String(RECIT), nullable=False, default="")
    appris: Mapped[str] = mapped_column(String(RECIT), nullable=False, default="")
    reutiliser: Mapped[str] = mapped_column(String(RECIT), nullable=False, default="")
    chiffres: Mapped[list[dict[str, str]]] = mapped_column(JSONB, nullable=False, default=list)
    # Vide : un brouillon, que seule la direction lit.
    publie_le: Mapped[date | None] = mapped_column(Date)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Proposition(IdMixin, HorodatageMixin, Base):
    """Ce qu'un partenaire propose : prendre part à une mission, ou sa propre campagne. Rien ne
    s'ouvre ni ne se publie avant la réponse de la direction."""

    __tablename__ = "propositions"
    __table_args__ = (
        CheckConstraint(_dans("genre", GenreProposition), name="genre_valide"),
        CheckConstraint(_dans("statut", StatutProposition), name="statut_valide"),
        CheckConstraint(_dans("nature", NaturePartenariat), name="nature_valide"),
        CheckConstraint(
            "(genre = 'participation') = (activite_id IS NOT NULL)", name="mission_nommee"
        ),
        # Une seule proposition vivante par structure et par mission.
        Index(
            "uq_propositions_mission",
            "structure_id",
            "activite_id",
            unique=True,
            postgresql_where=text("statut IN ('en_attente', 'acceptee')"),
        ),
        Index("ix_propositions_statut", "statut", "cree_le"),
    )

    genre: Mapped[str] = mapped_column(String(14), nullable=False)
    structure_id: Mapped[UUID] = mapped_column(
        ForeignKey("structures.id", ondelete="RESTRICT"), nullable=False
    )
    # Vide une fois le compte effacé : la proposition reste celle de la structure.
    compte_id: Mapped[UUID | None] = mapped_column(Uuid, index=True)
    activite_id: Mapped[UUID | None] = mapped_column(ForeignKey("activites.id", ondelete="CASCADE"))
    # Celle de la mission ; pour une campagne proposée, celle qui a été ouverte.
    campagne_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), index=True
    )
    # Ce que la structure apporte, et comment.
    nature: Mapped[str] = mapped_column(String(14), nullable=False, default=NaturePartenariat.AUTRE)
    apport: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    # La campagne proposée.
    nom: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    theme: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    objectif: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    public: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    commune: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    debut_le: Mapped[date | None] = mapped_column(Date)
    fin_le: Mapped[date | None] = mapped_column(Date)
    statut: Mapped[str] = mapped_column(
        String(12), nullable=False, default=StatutProposition.EN_ATTENTE
    )
    reponse: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    decide_par: Mapped[UUID | None] = mapped_column(Uuid)
    decide_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class Partenariat(IdMixin, HorodatageMixin, Base):
    """Ce qu'une structure apporte à la campagne : demandé, promis, reçu ; la prochaine action ;
    ce que la campagne lui doit en retour."""

    __tablename__ = "partenariats"
    __table_args__ = (
        CheckConstraint(_dans("nature", NaturePartenariat), name="nature_valide"),
        CheckConstraint(_dans("statut", StatutPartenariat), name="statut_valide"),
        CheckConstraint(
            "(montant_demande IS NULL OR montant_demande >= 0) AND "
            "(montant_promis IS NULL OR montant_promis >= 0) AND "
            "(montant_recu IS NULL OR montant_recu >= 0)",
            name="montants_positifs",
        ),
        Index("ix_partenariats_campagne", "campagne_id"),
        Index("ix_partenariats_structure", "structure_id"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    structure_id: Mapped[UUID] = mapped_column(
        ForeignKey("structures.id", ondelete="RESTRICT"), nullable=False
    )
    nature: Mapped[str] = mapped_column(
        String(14), nullable=False, default=NaturePartenariat.FINANCIER
    )
    objet: Mapped[str] = mapped_column(String(TEXTE), nullable=False)
    # En FCFA ; vides pour un soutien qui ne se chiffre pas.
    montant_demande: Mapped[int | None] = mapped_column(BigInteger)
    montant_promis: Mapped[int | None] = mapped_column(BigInteger)
    montant_recu: Mapped[int | None] = mapped_column(BigInteger)
    statut: Mapped[str] = mapped_column(
        String(12), nullable=False, default=StatutPartenariat.A_CONTACTER
    )
    prochaine_action: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    echeance: Mapped[date | None] = mapped_column(Date)
    # Ce que la campagne doit au partenaire : son logo sur les affiches, un rapport, une mention.
    contrepartie: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    contrepartie_rendue: Mapped[bool] = mapped_column(nullable=False, default=False)
    # Quand la structure a répondu elle-même, depuis son espace, à ce qui lui est demandé.
    repondu_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class AvisDonne(IdMixin, Base):
    """Ce compte a donné son avis sur cette campagne : une fois, pas deux. Ses réponses ne sont
    pas gardées ici, ni ailleurs avec son nom (voir AvisTotal)."""

    __tablename__ = "avis_donnes"
    __table_args__ = (UniqueConstraint("campagne_id", "compte_id", name="uq_avis_donnes_compte"),)

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    compte_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)


class AvisTotal(Base):
    """Le nombre de bénévoles qui ont donné cette réponse à cette question. Rien ne relie une
    réponse à une personne : il n'y a pas de ligne par avis, seulement ces totaux."""

    __tablename__ = "avis_totaux"
    __table_args__ = (
        CheckConstraint("note BETWEEN 1 AND 4", name="note_valide"),
        CheckConstraint("nombre >= 0", name="nombre_positif"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), primary_key=True
    )
    question: Mapped[str] = mapped_column(String(12), primary_key=True)
    note: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    nombre: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Compteur(Base):
    """Nombre de fiches d'un type, tenu dans la transaction qui les crée : le plafond se vérifie
    sans recompter la table."""

    __tablename__ = "compteurs"

    cle: Mapped[str] = mapped_column(String(40), primary_key=True)
    valeur: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Reglage(Base):
    """Réglage de l'instance (l'éditeur unique de l'annuaire…) ; tout changement est journalisé."""

    __tablename__ = "reglages"

    cle: Mapped[str] = mapped_column(String(40), primary_key=True)
    valeur: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class JournalAudit(JournalAuditMixin, Base):
    __tablename__ = "journal_audit"


class CompteurLimite(LimiteDebitMixin, Base):
    """Compteurs des limites de débit, partagés par les processus du service (socle.limites)."""

    __tablename__ = "limites_debit"


class AttestationEmise(IdMixin, Base):
    """Une attestation de participation remise : un numéro par bénévole et par campagne, gardé
    d'un téléchargement à l'autre, que l'on vérifie en ligne (QR code imprimé sur le document).

    Le nom du titulaire s'efface avec la fiche, ou à la fin de conservation de la campagne : le
    numéro reste alors vérifiable, sans nom."""

    __tablename__ = "attestations"
    __table_args__ = (
        UniqueConstraint("campagne_id", "profil_id", name="uq_attestations_campagne_profil"),
        Index("ix_attestations_profil", "profil_id"),
    )

    numero: Mapped[str] = mapped_column(String(24), nullable=False, unique=True)
    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    profil_id: Mapped[UUID | None] = mapped_column(ForeignKey("profils.id", ondelete="SET NULL"))
    titulaire: Mapped[str] = mapped_column(String(2 * NOM + 1), nullable=False, default="")
    premiere_le: Mapped[date] = mapped_column(Date, nullable=False)
    emise_le: Mapped[date] = mapped_column(Date, nullable=False)
    emissions: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class LogoAttestation(IdMixin, Base):
    """Un logo de plus sur les attestations de la campagne : la structure qui la porte, le
    symbole du thème, ou un partenaire. Une image des fichiers de la campagne ; sans clé
    étrangère vers elle : un fichier retiré fait simplement disparaître le logo de la page.

    Un partenaire n'apparaît qu'une fois son accord écrit consigné (`accord`)."""

    __tablename__ = "logos_attestation"
    __table_args__ = (
        CheckConstraint(_dans("role", RoleLogo), name="role_valide"),
        Index("ix_logos_attestation_campagne", "campagne_id", "position"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    fichier_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    role: Mapped[str] = mapped_column(String(12), nullable=False)
    nom: Mapped[str] = mapped_column(String(NOM), nullable=False, default="")
    # Pour un partenaire : son accord écrit pour paraître (référence du courrier, date…).
    accord: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


MESSAGE = 1000  # un message de discussion : plus long qu'une fiche, toujours court


class Conversation(IdMixin, HorodatageMixin, Base):
    """Un fil de discussion d'une campagne : un salon (équipe, bénévoles, partenaires), ou une
    conversation privée entre deux comptes, dont l'un au moins coordonne la campagne.

    Qui lit un salon ne s'écrit pas ici : c'est le rôle et le périmètre de chacun, relus à chaque
    appel (campagnes.messagerie). Un fil s'efface avec les données nominatives de la campagne."""

    __tablename__ = "conversations"
    __table_args__ = (
        CheckConstraint(
            "(salon IS NOT NULL AND compte_a IS NULL AND compte_b IS NULL) OR "
            "(salon IS NULL AND prive_cle IS NOT NULL)",
            name="salon_ou_prive",
        ),
        CheckConstraint(f"salon IS NULL OR {_dans('salon', Salon)}", name="salon_valide"),
        CheckConstraint(_dans("ecriture", Ecriture), name="ecriture_valide"),
        UniqueConstraint("campagne_id", "salon", name="uq_conversations_salon"),
        UniqueConstraint("campagne_id", "prive_cle", name="uq_conversations_prive"),
        Index("ix_conversations_compte_a", "compte_a"),
        Index("ix_conversations_compte_b", "compte_b"),
    )

    campagne_id: Mapped[UUID] = mapped_column(
        ForeignKey("campagnes.id", ondelete="CASCADE"), nullable=False
    )
    salon: Mapped[str | None] = mapped_column(String(12))
    # Conversation privée : les deux comptes, dans l'ordre de leurs identifiants ; vide une fois
    # que la personne a effacé ses données. `prive_cle` garde la paire d'origine, pour qu'une
    # même paire n'ait qu'un fil par campagne.
    compte_a: Mapped[UUID | None] = mapped_column(Uuid)
    compte_b: Mapped[UUID | None] = mapped_column(Uuid)
    nom_a: Mapped[str] = mapped_column(String(NOM), nullable=False, default="")
    nom_b: Mapped[str] = mapped_column(String(NOM), nullable=False, default="")
    prive_cle: Mapped[str | None] = mapped_column(String(80))
    ecriture: Mapped[str] = mapped_column(
        String(12), nullable=False, default=Ecriture.TOUS, server_default=Ecriture.TOUS
    )
    dernier_numero: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dernier_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MessageConversation(IdMixin, Base):
    """Un message. Il n'est jamais modifié : son auteur ou la coordination peut le retirer, avec
    un motif journalisé ; le texte disparaît alors, restent l'auteur, la date et le motif."""

    __tablename__ = "messages"
    __table_args__ = (
        UniqueConstraint("conversation_id", "numero", name="uq_messages_numero"),
        Index("ix_messages_auteur", "auteur_compte"),
        Index(
            "ix_messages_epingles",
            "conversation_id",
            postgresql_where=text("epingle"),
        ),
    )

    conversation_id: Mapped[UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    numero: Mapped[int] = mapped_column(Integer, nullable=False)
    # Vide une fois que la personne a effacé ses données.
    auteur_compte: Mapped[UUID | None] = mapped_column(Uuid)
    auteur_nom: Mapped[str] = mapped_column(String(NOM), nullable=False, default="")
    auteur_role: Mapped[str] = mapped_column(String(24), nullable=False, default="")
    texte: Mapped[str] = mapped_column(String(MESSAGE), nullable=False, default="")
    reponse_a: Mapped[UUID | None] = mapped_column(ForeignKey("messages.id", ondelete="SET NULL"))
    important: Mapped[bool] = mapped_column(nullable=False, default=False)
    epingle: Mapped[bool] = mapped_column(nullable=False, default=False)
    envoye_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    retire_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retire_par: Mapped[str] = mapped_column(String(NOM), nullable=False, default="")
    motif_retrait: Mapped[str] = mapped_column(String(TEXTE), nullable=False, default="")


class LectureConversation(Base):
    """Où en est un compte dans un fil : le dernier numéro lu, s'il a déjà été prévenu par
    Telegram depuis (un seul message d'alerte tant qu'il n'a pas lu), et s'il a coupé les
    alertes de ce fil."""

    __tablename__ = "lectures"
    __table_args__ = (Index("ix_lectures_compte", "compte_id"),)

    conversation_id: Mapped[UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), primary_key=True
    )
    compte_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    lu_jusqu_a: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    prevenu: Mapped[bool] = mapped_column(nullable=False, default=False)
    muet: Mapped[bool] = mapped_column(nullable=False, default=False)
