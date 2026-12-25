"""Demandes des structures, blanchisseries partenaires, contrats, collectes comptées, SMS.

Aucune donnée de santé : on compte des draps et des blouses, jamais des patients. Montants en
FCFA, en entiers ; téléphones en E.164.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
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
    Numeric,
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

from prestations.config import ROLES
from prestations.etats import (
    Formule,
    IssueManquant,
    ModeTarif,
    MoyenPaiement,
    StatutCollecte,
    StatutContrat,
    StatutDemande,
    StatutProjet,
    StatutPublication,
    TypePartenaire,
)
from prestations.linge import Article, Service, TypeStructure, valeurs_sql
from prestations.studio import Canal, Forme
from socle.audit import JournalAuditMixin
from socle.db import CONVENTION_NOMMAGE, HorodatageMixin, IdMixin
from socle.limites import LimiteDebitMixin


def _maintenant() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=CONVENTION_NOMMAGE)


class Partenaire(IdMixin, HorodatageMixin, Base):
    """Blanchisserie ou pressing qui lave pour nous. Notre propre blanchisserie, une fois
    ouverte, sera un partenaire « interne » : collectes et relevés ne changent pas."""

    __tablename__ = "partenaires"
    __table_args__ = (
        CheckConstraint(f"type IN ({valeurs_sql(TypePartenaire)})", name="type_valide"),
        CheckConstraint(f"mode_tarif IN ({valeurs_sql(ModeTarif)})", name="mode_tarif_valide"),
        CheckConstraint("delai_jours BETWEEN 0 AND 14", name="delai_valide"),
        CheckConstraint("tarif_kg IS NULL OR tarif_kg >= 0", name="tarif_kg_positif"),
        CheckConstraint(
            f"mode_tarif <> '{ModeTarif.KG}' OR tarif_kg IS NOT NULL", name="tarif_kg_requis"
        ),
        CheckConstraint(
            "capacite_pieces_jour IS NULL OR capacite_pieces_jour > 0", name="capacite_positive"
        ),
    )

    nom: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    est_interne: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    contact: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    telephone: Mapped[str] = mapped_column(String(20), nullable=False)  # E.164
    quartier: Mapped[str] = mapped_column(
        String(160), nullable=False, default="", server_default=""
    )
    # Délai habituel entre le dépôt du linge et le linge prêt, en jours.
    delai_jours: Mapped[int] = mapped_column(nullable=False, default=2, server_default="2")
    capacite_pieces_jour: Mapped[int | None] = mapped_column()  # indicative
    # Ce que le partenaire nous facture : un prix par article (FCFA par pièce), ou au kilo.
    mode_tarif: Mapped[str] = mapped_column(
        String(10), nullable=False, default=ModeTarif.PIECE, server_default=ModeTarif.PIECE.value
    )
    tarifs: Mapped[dict[str, int]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    tarif_kg: Mapped[int | None] = mapped_column()
    # Visite faite : linge médical lavé à part, à haute température, séchage et stockage propres.
    hygiene_verifiee_le: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    est_actif: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())
    # Lien du partenaire vers son écran : seule l'empreinte de la clé est gardée.
    empreinte_cle: Mapped[str | None] = mapped_column(String(64), unique=True)


class Contrat(IdMixin, HorodatageMixin, Base):
    """Accord avec une structure : quel linge, quels jours, quel partenaire, à quel prix.

    Jours de collecte au format ISO (1 : lundi … 7 : dimanche) ; aucun jour : collectes sur
    appel seulement. Le rythme se négocie structure par structure.
    """

    __tablename__ = "contrats"
    __table_args__ = (
        CheckConstraint(f"service IN ({valeurs_sql(Service)})", name="service_valide"),
        CheckConstraint(
            f"type_structure IN ({valeurs_sql(TypeStructure)})", name="type_structure_valide"
        ),
        CheckConstraint(f"statut IN ({valeurs_sql(StatutContrat)})", name="statut_valide"),
        CheckConstraint(f"formule IN ({valeurs_sql(Formule)})", name="formule_valide"),
        CheckConstraint(
            "jours_collecte <@ ARRAY[1, 2, 3, 4, 5, 6, 7]::smallint[]", name="jours_valides"
        ),
        CheckConstraint("delai_retour_jours BETWEEN 1 AND 14", name="delai_valide"),
        CheckConstraint(
            f"formule <> '{Formule.FORFAIT}' OR forfait_mensuel IS NOT NULL",
            name="forfait_requis",
        ),
        CheckConstraint(
            "coalesce(forfait_mensuel, 0) >= 0 AND coalesce(pieces_incluses, 0) >= 0 "
            "AND coalesce(prix_piece_supplementaire, 0) >= 0",
            name="montants_positifs",
        ),
        CheckConstraint("fin_le IS NULL OR fin_le >= debut_le", name="dates_coherentes"),
        CheckConstraint("cout_passage IS NULL OR cout_passage >= 0", name="cout_passage_positif"),
    )

    numero: Mapped[int] = mapped_column(Integer, Identity(start=101), unique=True, nullable=False)
    service: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=Service.ENTRETIEN_LINGE,
        server_default=Service.ENTRETIEN_LINGE.value,
    )
    statut: Mapped[str] = mapped_column(
        String(20), index=True, nullable=False, default=StatutContrat.ACTIF
    )
    structure: Mapped[str] = mapped_column(String(160), nullable=False)
    type_structure: Mapped[str] = mapped_column(String(20), nullable=False)
    contact: Mapped[str] = mapped_column(String(120), nullable=False)
    telephone: Mapped[str] = mapped_column(String(20), nullable=False)  # E.164
    # Lieu de collecte : quartier, rue, repère, à qui s'adresser.
    adresse: Mapped[str] = mapped_column(String(300), nullable=False)
    partenaire_id: Mapped[UUID | None] = mapped_column(ForeignKey("partenaires.id"), index=True)
    jours_collecte: Mapped[list[int]] = mapped_column(
        ARRAY(SmallInteger), nullable=False, default=list, server_default="{}"
    )
    # Délai promis à la structure entre l'enlèvement et le retour, en jours (dimanche exclu).
    delai_retour_jours: Mapped[int] = mapped_column(nullable=False, default=3, server_default="3")
    formule: Mapped[str] = mapped_column(String(10), nullable=False)
    tarifs: Mapped[dict[str, int]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )  # FCFA par pièce rendue (formule à la pièce)
    forfait_mensuel: Mapped[int | None] = mapped_column()
    pieces_incluses: Mapped[int | None] = mapped_column()  # par mois ; vide : sans limite
    prix_piece_supplementaire: Mapped[int | None] = mapped_column()
    # Premier et dernier mois du forfait : aux jours du contrat (vrai), ou comptés entiers.
    forfait_au_prorata: Mapped[bool] = mapped_column(
        nullable=False, default=True, server_default=true()
    )
    # Essence et temps d'un passage, si cette structure coûte plus que le réglage commun.
    cout_passage: Mapped[int | None] = mapped_column()
    sms_actifs: Mapped[bool] = mapped_column(nullable=False, default=True, server_default=true())
    # Depuis quand les jours de collecte sont ceux-ci : un passage oublié ne se cherche pas avant.
    calendrier_depuis: Mapped[date | None] = mapped_column(Date)
    ordre_tournee: Mapped[int | None] = mapped_column()  # vide : après les autres, par nom
    # Lien d'une carte ou « latitude, longitude » ; vide : la carte cherche l'adresse.
    position_carte: Mapped[str] = mapped_column(
        String(300), nullable=False, default="", server_default=""
    )
    # Lien de suivi de la structure (messagerie) : seule l'empreinte est gardée ; vide tant que
    # l'équipe n'a pas envoyé le lien.
    empreinte_cle_suivi: Mapped[str | None] = mapped_column(String(64), unique=True)
    debut_le: Mapped[date] = mapped_column(Date, nullable=False)
    fin_le: Mapped[date | None] = mapped_column(Date)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")

    partenaire: Mapped[Partenaire | None] = relationship(lazy="raise")

    @property
    def reference(self) -> str:
        return f"CT-{self.numero}"


class Suspension(IdMixin, Base):
    """Période où un contrat est suspendu : ni passage, ni forfait. Le jour de la suspension
    n'est plus dû ; celui de la reprise (`fin_le`) l'est de nouveau."""

    __tablename__ = "suspensions"
    __table_args__ = (
        CheckConstraint("fin_le IS NULL OR fin_le >= debut_le", name="dates_coherentes"),
        Index(
            "uq_suspensions_en_cours",
            "contrat_id",
            unique=True,
            postgresql_where=text("fin_le IS NULL"),
        ),
    )

    contrat_id: Mapped[UUID] = mapped_column(
        ForeignKey("contrats.id", ondelete="CASCADE"), index=True, nullable=False
    )
    debut_le: Mapped[date] = mapped_column(Date, nullable=False)
    fin_le: Mapped[date | None] = mapped_column(Date)


class Demande(IdMixin, HorodatageMixin, Base):
    """Demande d'une structure, envoyée depuis la page publique ; l'équipe la rappelle."""

    __tablename__ = "demandes"
    __table_args__ = (
        CheckConstraint(f"service IN ({valeurs_sql(Service)})", name="service_valide"),
        CheckConstraint(
            f"type_structure IN ({valeurs_sql(TypeStructure)})", name="type_structure_valide"
        ),
        CheckConstraint(f"statut IN ({valeurs_sql(StatutDemande)})", name="statut_valide"),
        CheckConstraint(
            "collectes_par_semaine IS NULL OR collectes_par_semaine BETWEEN 1 AND 7",
            name="collectes_valides",
        ),
    )

    numero: Mapped[int] = mapped_column(Integer, Identity(start=101), unique=True, nullable=False)
    service: Mapped[str] = mapped_column(String(30), nullable=False)
    statut: Mapped[str] = mapped_column(
        String(20), index=True, nullable=False, default=StatutDemande.NOUVELLE
    )
    structure: Mapped[str] = mapped_column(String(160), nullable=False)
    type_structure: Mapped[str] = mapped_column(String(20), nullable=False)
    contact: Mapped[str] = mapped_column(String(120), nullable=False)
    telephone: Mapped[str] = mapped_column(String(20), index=True, nullable=False)  # E.164
    quartier: Mapped[str] = mapped_column(String(160), nullable=False)
    # Pièces par semaine, estimées par la structure, par article.
    volumes: Mapped[dict[str, int]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    collectes_par_semaine: Mapped[int | None] = mapped_column()
    # Services du studio : canaux, publications par mois, échéance (schemas.BesoinsStudio).
    besoins: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    message: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    notes_equipe: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    contrat_id: Mapped[UUID | None] = mapped_column(ForeignKey("contrats.id"), index=True)

    @property
    def reference(self) -> str:
        return f"DE-{self.numero}"


class Collecte(IdMixin, HorodatageMixin, Base):
    """Un tour du linge : compté à la structure, lavé chez le partenaire, recompté au retour.

    Une collecte n'existe qu'une fois enlevée (ou demandée hors calendrier) : la tournée du jour
    se lit dans le calendrier des contrats, rien n'est planifié d'avance en base.
    """

    __tablename__ = "collectes"
    __table_args__ = (
        CheckConstraint(f"statut IN ({valeurs_sql(StatutCollecte)})", name="statut_valide"),
        CheckConstraint("sacs IS NULL OR sacs >= 0", name="sacs_positifs"),
        CheckConstraint("poids_kg IS NULL OR poids_kg > 0", name="poids_positif"),
        CheckConstraint("cout_kg IS NULL OR cout_kg >= 0", name="cout_kg_positif"),
        # Une seule collecte par contrat et par jour (hors annulées) : deux agents ne comptent
        # pas deux fois le même linge.
        Index(
            "uq_collectes_contrat_jour",
            "contrat_id",
            "prevue_le",
            unique=True,
            postgresql_where=text("statut <> 'annulee'"),
        ),
    )

    numero: Mapped[int] = mapped_column(Integer, Identity(start=1001), unique=True, nullable=False)
    contrat_id: Mapped[UUID] = mapped_column(ForeignKey("contrats.id"), index=True, nullable=False)
    partenaire_id: Mapped[UUID | None] = mapped_column(ForeignKey("partenaires.id"), index=True)
    prevue_le: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    statut: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    enlevee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deposee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    prete_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rendue_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    annulee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retour_prevu_le: Mapped[date | None] = mapped_column(Date, index=True)
    sacs: Mapped[int | None] = mapped_column()
    poids_kg: Mapped[Decimal | None] = mapped_column(Numeric(6, 1))  # pesé au dépôt
    cout_kg: Mapped[int | None] = mapped_column()  # tarif au kilo du partenaire, au dépôt
    # Qui a remis le linge à la structure, qui l'a reçu au retour (nom et fonction).
    remis_par: Mapped[str] = mapped_column(
        String(120), nullable=False, default="", server_default=""
    )
    recu_par: Mapped[str] = mapped_column(
        String(120), nullable=False, default="", server_default=""
    )
    # Taches, accrocs, sacs mal fermés… à l'enlèvement puis au retour ; jamais un nom de patient.
    observations: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    observations_retour: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    motif_annulation: Mapped[str] = mapped_column(
        String(200), nullable=False, default="", server_default=""
    )
    enlevee_par: Mapped[UUID | None] = mapped_column(Uuid)  # compte de l'agent
    rendue_par: Mapped[UUID | None] = mapped_column(Uuid)
    # Clé tirée par le téléphone à chaque saisie : un envoi rejoué (réseau coupé avant la
    # réponse) est reconnu et ne compte pas deux fois.
    cle_enlevement: Mapped[UUID | None] = mapped_column(Uuid)
    cle_depot: Mapped[UUID | None] = mapped_column(Uuid)
    cle_retour: Mapped[UUID | None] = mapped_column(Uuid)

    contrat: Mapped[Contrat] = relationship(lazy="raise")
    partenaire: Mapped[Partenaire | None] = relationship(lazy="raise")
    lignes: Mapped[list["LigneCollecte"]] = relationship(
        cascade="all, delete-orphan", order_by="LigneCollecte.position", lazy="raise"
    )
    signatures: Mapped[list["Signature"]] = relationship(lazy="raise", viewonly=True)

    @property
    def reference(self) -> str:
        return f"BC-{self.numero}"


class LigneCollecte(IdMixin, Base):
    """Un article d'une collecte : compté à l'enlèvement, recompté au retour."""

    __tablename__ = "lignes_collecte"
    __table_args__ = (
        CheckConstraint(f"article IN ({valeurs_sql(Article)})", name="article_valide"),
        CheckConstraint(
            "quantite_enlevee >= 0 AND coalesce(quantite_rendue, 0) >= 0",
            name="quantites_positives",
        ),
        CheckConstraint(
            "coalesce(prix_unitaire, 0) >= 0 AND coalesce(cout_unitaire, 0) >= 0",
            name="prix_positifs",
        ),
        UniqueConstraint("collecte_id", "article", "precision"),
    )

    collecte_id: Mapped[UUID] = mapped_column(
        ForeignKey("collectes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    position: Mapped[int] = mapped_column(nullable=False, default=0)
    article: Mapped[str] = mapped_column(String(20), nullable=False)
    precision: Mapped[str] = mapped_column(
        String(80), nullable=False, default="", server_default=""
    )
    quantite_enlevee: Mapped[int] = mapped_column(nullable=False)
    quantite_rendue: Mapped[int | None] = mapped_column()
    # Prix facturé à la structure (formule à la pièce), relevé dans le contrat à l'enlèvement ;
    # prix payé au partenaire (tarif à la pièce), relevé à son tarif au dépôt. Vides si le tarif
    # manquait : le relevé prend alors le tarif du moment, ou signale qu'il est à fixer.
    prix_unitaire: Mapped[int | None] = mapped_column()
    cout_unitaire: Mapped[int | None] = mapped_column()

    reglements: Mapped[list["ReglementManquant"]] = relationship(
        order_by="ReglementManquant.cree_le", lazy="raise", passive_deletes=True
    )

    @property
    def a_regler(self) -> int:
        """Pièces manquantes au retour qui ne sont encore ni retrouvées, ni remplacées, ni
        remboursées. Rien tant que le linge n'est pas revenu."""
        if self.quantite_rendue is None:
            return 0
        reglees = sum(r.quantite for r in self.reglements)
        return max(0, self.quantite_enlevee - self.quantite_rendue - reglees)


class ReglementManquant(IdMixin, Base):
    """Une pièce manquante retrouvée, remplacée ou remboursée. Ne change ni le compte du retour,
    ni la facture : la pièce se règle à part."""

    __tablename__ = "reglements_manquants"
    __table_args__ = (
        CheckConstraint(f"issue IN ({valeurs_sql(IssueManquant)})", name="issue_valide"),
        CheckConstraint("quantite > 0", name="quantite_positive"),
        CheckConstraint("montant IS NULL OR montant >= 0", name="montant_positif"),
    )

    ligne_id: Mapped[UUID] = mapped_column(
        ForeignKey("lignes_collecte.id", ondelete="CASCADE"), index=True, nullable=False
    )
    issue: Mapped[str] = mapped_column(String(12), nullable=False)
    quantite: Mapped[int] = mapped_column(nullable=False)
    montant: Mapped[int | None] = mapped_column()  # remboursé à la structure, en FCFA
    note: Mapped[str] = mapped_column(String(200), nullable=False, default="", server_default="")
    regle_par: Mapped[UUID | None] = mapped_column(Uuid)
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_maintenant
    )


class Signature(IdMixin, Base):
    """Signature au doigt de la personne qui remet ou reçoit le linge (facultative), en PNG."""

    __tablename__ = "signatures"
    __table_args__ = (
        CheckConstraint("moment IN ('enlevement', 'retour')", name="moment_valide"),
        UniqueConstraint("collecte_id", "moment"),
    )

    collecte_id: Mapped[UUID] = mapped_column(
        ForeignKey("collectes.id", ondelete="CASCADE"), nullable=False
    )
    moment: Mapped[str] = mapped_column(String(10), nullable=False)
    image: Mapped[bytes] = mapped_column(LargeBinary, nullable=False, deferred=True)


class CompteurFactures(Base):
    """Dernier numéro de facture attribué, par année : verrouillé à chaque facture, il donne une
    numérotation continue, sans trou ni doublon."""

    __tablename__ = "compteurs_factures"

    annee: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    dernier: Mapped[int] = mapped_column(nullable=False, default=0)


class Facture(IdMixin, Base):
    """Facture d'un mois pour un contrat. Le relevé, l'émetteur et ses mentions y sont figés : ce
    qui change ensuite ne la modifie pas. Une erreur s'annule avec un motif ; le numéro reste."""

    __tablename__ = "factures"
    __table_args__ = (
        UniqueConstraint("annee", "numero"),
        CheckConstraint("montant > 0", name="montant_positif"),
        Index(
            "uq_factures_contrat_mois",
            "contrat_id",
            "mois",
            unique=True,
            postgresql_where=text("annulee_le IS NULL"),
        ),
    )

    contrat_id: Mapped[UUID] = mapped_column(ForeignKey("contrats.id"), nullable=False)
    mois: Mapped[str] = mapped_column(String(7), index=True, nullable=False)  # AAAA-MM
    annee: Mapped[int] = mapped_column(nullable=False)
    numero: Mapped[int] = mapped_column(nullable=False)
    montant: Mapped[int] = mapped_column(nullable=False)
    releve: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)  # schemas.Releve
    coordonnees: Mapped[str] = mapped_column(Text, nullable=False)
    mentions_legales: Mapped[str] = mapped_column(Text, nullable=False)
    emise_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_maintenant
    )
    emise_par: Mapped[UUID | None] = mapped_column(Uuid)
    echeance_le: Mapped[date] = mapped_column(Date, nullable=False)
    # Lien donné : parti par SMS, ou remis à la gestion pour WhatsApp.
    envoyee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    empreinte_cle: Mapped[str | None] = mapped_column(String(64), unique=True)
    annulee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    motif_annulation: Mapped[str] = mapped_column(
        String(200), nullable=False, default="", server_default=""
    )

    contrat: Mapped[Contrat] = relationship(lazy="raise")
    paiements: Mapped[list["Paiement"]] = relationship(order_by="Paiement.recu_le", lazy="raise")

    @property
    def reference(self) -> str:
        return f"P{self.annee}-{self.numero:05d}"  # P : Prestations ; Bibou numérote en F

    @property
    def paye(self) -> int:
        return sum(p.montant for p in self.paiements if p.annule_le is None)


class Paiement(IdMixin, Base):
    """Versement reçu d'une structure pour une facture. Une erreur s'annule, rien ne s'efface."""

    __tablename__ = "paiements"
    __table_args__ = (
        CheckConstraint(f"moyen IN ({valeurs_sql(MoyenPaiement)})", name="moyen_valide"),
        CheckConstraint("montant > 0", name="montant_positif"),
    )

    facture_id: Mapped[UUID] = mapped_column(ForeignKey("factures.id"), index=True, nullable=False)
    montant: Mapped[int] = mapped_column(nullable=False)
    moyen: Mapped[str] = mapped_column(String(15), nullable=False)
    recu_le: Mapped[date] = mapped_column(Date, nullable=False)
    reference: Mapped[str] = mapped_column(
        String(80), nullable=False, default="", server_default=""
    )
    note_par: Mapped[UUID | None] = mapped_column(Uuid)
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_maintenant
    )
    annule_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    motif_annulation: Mapped[str] = mapped_column(
        String(200), nullable=False, default="", server_default=""
    )


class Reglages(Base):
    """Une seule ligne : ce que la gestion règle à l'écran. Un texte vide laisse la valeur du
    serveur (prestations.config)."""

    __tablename__ = "reglages"
    __table_args__ = (
        CheckConstraint("id = 1", name="ligne_unique"),
        CheckConstraint("delai_paiement_jours BETWEEN 0 AND 180", name="delai_paiement_valide"),
        CheckConstraint("cout_passage IS NULL OR cout_passage >= 0", name="cout_passage_positif"),
        CheckConstraint(
            "delai_piece_perdue_jours IS NULL OR delai_piece_perdue_jours BETWEEN 1 AND 180",
            name="delai_piece_perdue_valide",
        ),
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False, default=1)
    coordonnees: Mapped[str] = mapped_column(Text, nullable=False, default="")
    mentions_legales: Mapped[str] = mapped_column(Text, nullable=False, default="")
    delai_paiement_jours: Mapped[int] = mapped_column(nullable=False, default=30)
    cout_passage: Mapped[int | None] = mapped_column()
    regle_pieces_perdues: Mapped[str] = mapped_column(Text, nullable=False, default="")
    delai_piece_perdue_jours: Mapped[int | None] = mapped_column()
    second_code_exige: Mapped[bool] = mapped_column(nullable=False, default=False)


class JourFerie(IdMixin, Base):
    """Jour férié à date variable (fêtes musulmanes) ou décidé pour l'année ; ceux à date fixe
    sont dans prestations.feries."""

    __tablename__ = "jours_feries"

    jour: Mapped[date] = mapped_column(Date, unique=True, nullable=False)
    nom: Mapped[str] = mapped_column(String(80), nullable=False)


class MembreEquipe(IdMixin, HorodatageMixin, Base):
    """Qui a reçu un rôle depuis l'écran de l'équipe. Le droit lui-même vit dans Comptes."""

    __tablename__ = "membres_equipe"
    __table_args__ = (
        UniqueConstraint("compte_id", "role"),
        CheckConstraint(
            "role IN ({})".format(", ".join(f"'{role}'" for role in ROLES)), name="role_valide"
        ),
    )

    compte_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    telephone: Mapped[str] = mapped_column(String(20), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False)


class ProjetStudio(IdMixin, HorodatageMixin, Base):
    """Un projet du studio : l'offre écrite, l'accord daté de la structure, puis le travail."""

    __tablename__ = "projets_studio"
    __table_args__ = (
        CheckConstraint(f"statut IN ({valeurs_sql(StatutProjet)})", name="statut_valide"),
        CheckConstraint(f"forme IN ({valeurs_sql(Forme)})", name="forme_valide"),
        CheckConstraint("montant >= 0", name="montant_positif"),
    )

    numero: Mapped[int] = mapped_column(Integer, Identity(start=101), unique=True, nullable=False)
    demande_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("demandes.id", ondelete="SET NULL"), unique=True
    )
    service: Mapped[str] = mapped_column(String(30), nullable=False)
    statut: Mapped[str] = mapped_column(
        String(12), index=True, nullable=False, default=StatutProjet.BROUILLON
    )
    structure: Mapped[str] = mapped_column(String(160), nullable=False)
    contact: Mapped[str] = mapped_column(String(120), nullable=False)
    telephone: Mapped[str] = mapped_column(String(20), nullable=False)  # E.164
    forme: Mapped[str] = mapped_column(String(10), nullable=False)
    offre: Mapped[str] = mapped_column(Text, nullable=False)  # ce qui est fait, et pour quand
    montant: Mapped[int] = mapped_column(nullable=False)  # par mois, ou pour le projet
    empreinte_cle: Mapped[str | None] = mapped_column(String(64), unique=True)
    envoyee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Réponse de la structure, depuis son lien : qui, quand.
    reponse_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reponse_par: Mapped[str] = mapped_column(
        String(120), nullable=False, default="", server_default=""
    )
    remarque: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")

    publications: Mapped[list["PublicationStudio"]] = relationship(
        order_by="PublicationStudio.prevue_le, PublicationStudio.id", lazy="raise"
    )
    bilans: Mapped[list["BilanStudio"]] = relationship(
        order_by="BilanStudio.mois.desc()", lazy="raise"
    )

    @property
    def reference(self) -> str:
        return f"ST-{self.numero}"


class PublicationStudio(IdMixin, HorodatageMixin, Base):
    """Une ligne du calendrier : rien ne se publie sans l'accord de la structure sur ce texte."""

    __tablename__ = "publications_studio"
    __table_args__ = (
        CheckConstraint(f"statut IN ({valeurs_sql(StatutPublication)})", name="statut_valide"),
        CheckConstraint(f"canal IN ({valeurs_sql(Canal)})", name="canal_valide"),
    )

    projet_id: Mapped[UUID] = mapped_column(
        ForeignKey("projets_studio.id", ondelete="CASCADE"), index=True, nullable=False
    )
    prevue_le: Mapped[date] = mapped_column(Date, nullable=False)
    canal: Mapped[str] = mapped_column(String(12), nullable=False)
    texte: Mapped[str] = mapped_column(Text, nullable=False)
    lien_visuel: Mapped[str] = mapped_column(
        String(500), nullable=False, default="", server_default=""
    )
    statut: Mapped[str] = mapped_column(
        String(10), nullable=False, default=StatutPublication.PROPOSEE
    )
    remarque: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    decidee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decidee_par: Mapped[str] = mapped_column(
        String(120), nullable=False, default="", server_default=""
    )
    publiee_le: Mapped[date | None] = mapped_column(Date)


class BilanStudio(IdMixin, HorodatageMixin, Base):
    """Le bilan d'un mois ; les publications se comptent dans le calendrier."""

    __tablename__ = "bilans_studio"
    __table_args__ = (
        UniqueConstraint("projet_id", "mois"),
        CheckConstraint(
            "coalesce(abonnes, 0) >= 0 AND coalesce(messages_recus, 0) >= 0",
            name="comptes_positifs",
        ),
    )

    projet_id: Mapped[UUID] = mapped_column(
        ForeignKey("projets_studio.id", ondelete="CASCADE"), nullable=False
    )
    mois: Mapped[str] = mapped_column(String(7), nullable=False)
    abonnes: Mapped[int | None] = mapped_column()
    messages_recus: Mapped[int | None] = mapped_column()
    commentaire: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")


class Message(IdMixin, Base):
    """Message du fil d'un contrat, entre la structure et l'équipe. Jamais modifié : retiré avec
    un motif (le texte est alors effacé) ; pas de donnée de santé."""

    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint("auteur IN ('structure', 'equipe')", name="auteur_valide"),
        Index("ix_messages_fil", "contrat_id", "cree_le"),
        Index(
            "ix_messages_a_lire",
            "contrat_id",
            "auteur",
            postgresql_where=text("lu_le IS NULL AND retire_le IS NULL"),
        ),
    )

    contrat_id: Mapped[UUID] = mapped_column(
        ForeignKey("contrats.id", ondelete="CASCADE"), nullable=False
    )
    auteur: Mapped[str] = mapped_column(String(10), nullable=False)
    auteur_id: Mapped[UUID | None] = mapped_column(Uuid)  # membre de l'équipe
    nom_auteur: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    texte: Mapped[str] = mapped_column(Text, nullable=False, default="")
    lu_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notifie: Mapped[bool] = mapped_column(nullable=False, default=False, server_default=false())
    retire_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retire_par: Mapped[UUID | None] = mapped_column(Uuid)
    motif_retrait: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_maintenant
    )


class Notification(IdMixin, Base):
    """SMS à envoyer (boîte d'envoi) ; jamais de donnée de santé dans le texte."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("etat IN ('a_envoyer', 'envoyee', 'echec')", name="etat_valide"),
    )

    objet_type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # demande, collecte, contrat…
    objet_id: Mapped[UUID] = mapped_column(Uuid, index=True, nullable=False)
    destinataire: Mapped[str] = mapped_column(String(20), nullable=False)  # E.164
    message: Mapped[str] = mapped_column(Text, nullable=False)
    etat: Mapped[str] = mapped_column(String(10), index=True, nullable=False, default="a_envoyer")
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


class JournalAudit(JournalAuditMixin, Base):
    __tablename__ = "journal_audit"


class CompteurLimite(LimiteDebitMixin, Base):
    """Compteurs des limites de débit, partagés par les processus du service (socle.limites)."""

    __tablename__ = "limites_debit"
