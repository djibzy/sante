"""Données reçues et renvoyées par l'API. Les vues de l'équipe de terrain ne portent aucun prix."""

import base64
import binascii
import re
from datetime import date, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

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
from prestations.linge import Article, Service, TypeStructure
from prestations.studio import Canal, Forme, est_du_studio

Quantite = Annotated[int, Field(ge=0, le=100_000)]
Prix = Annotated[int, Field(ge=0, le=1_000_000)]
Volumes = dict[Article, Quantite]
Tarifs = dict[Article, Prix]
RoleMembre = Literal["prestations:admin", "prestations:terrain"]
Mois = Annotated[str, Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", examples=["2026-11"])]


# --- Offre publique -------------------------------------------------------------------------


class ArticleOffre(BaseModel):
    code: Article
    libelle: str
    pluriel: str
    famille: str
    libelle_famille: str
    note: str


class Choix(BaseModel):
    code: str
    libelle: str


class ServiceStudio(BaseModel):
    code: Service
    libelle: str
    forme: Forme
    libelle_forme: str
    accroche: str
    inclus: list[str]


class Offre(BaseModel):
    services: list[Choix]
    articles: list[ArticleOffre]
    types_structure: list[Choix]
    studio: list[ServiceStudio] = Field(default_factory=list)
    canaux: list[Choix] = Field(default_factory=list)
    aucun_patient: str = ""


# --- Demandes ---------------------------------------------------------------------------------


class BesoinsStudio(BaseModel):
    """Ce que la structure dit de son besoin au studio ; le reste se précise au rappel."""

    canaux: list[Canal] = Field(default_factory=list, max_length=len(Canal))
    publications_par_mois: int | None = Field(None, ge=1, le=60)
    echeance: str = Field("", max_length=120, description="« Avant la journée de dépistage »")

    @field_validator("canaux")
    @classmethod
    def _sans_doublon(cls, canaux: list[Canal]) -> list[Canal]:
        return list(dict.fromkeys(canaux))

    @field_validator("echeance")
    @classmethod
    def _propre(cls, echeance: str) -> str:
        return " ".join(echeance.split())


class NouvelleDemande(BaseModel):
    service: Service = Service.ENTRETIEN_LINGE
    structure: str = Field(min_length=2, max_length=160)
    type_structure: TypeStructure
    contact: str = Field(min_length=2, max_length=120, description="Nom et fonction")
    telephone: str = Field(min_length=6, max_length=30)
    quartier: str = Field(min_length=2, max_length=160, description="Quartier et ville")
    volumes: Volumes = Field(default_factory=dict, description="Pièces par semaine, estimées")
    collectes_par_semaine: int | None = Field(None, ge=1, le=7)
    besoins: BesoinsStudio | None = Field(None, description="Services du studio seulement")
    message: str = Field("", max_length=1000)

    @model_validator(mode="after")
    def _selon_le_service(self) -> Self:
        if est_du_studio(self.service):
            if self.volumes or self.collectes_par_semaine is not None:
                raise ValueError("Pas de linge à compter pour un service du studio")
            if self.besoins is None:
                self.besoins = BesoinsStudio()
        elif self.besoins is not None:
            raise ValueError("Ces besoins concernent seulement les services du studio")
        return self


class DemandeRecue(BaseModel):
    reference: str
    message: str
    sms: bool = False  # un SMS de confirmation part vraiment


class DemandeVue(BaseModel):
    id: UUID
    reference: str
    service: Service
    libelle_service: str
    du_studio: bool
    statut: StatutDemande
    libelle_statut: str
    structure: str
    type_structure: TypeStructure
    libelle_type: str
    contact: str
    telephone: str
    quartier: str
    volumes: dict[str, int]
    besoins: BesoinsStudio | None
    pieces_par_semaine: int
    collectes_par_semaine: int | None
    message: str
    notes_equipe: str
    contrat_reference: str | None
    projet_reference: str | None = None
    cree_le: datetime
    modifie_le: datetime


class ModificationDemande(BaseModel):
    statut: StatutDemande | None = None
    notes_equipe: str | None = Field(None, max_length=2000)

    @field_validator("statut")
    @classmethod
    def _pas_signee_a_la_main(cls, statut: StatutDemande | None) -> StatutDemande | None:
        if statut == StatutDemande.SIGNEE:
            raise ValueError("Une demande est signée en créant son contrat")
        return statut


class PageDemandes(BaseModel):
    elements: list[DemandeVue]
    total: int
    nouvelles: int


# --- Partenaires ------------------------------------------------------------------------------


class _ChampsPartenaire(BaseModel):
    nom: str = Field(min_length=2, max_length=120)
    type: TypePartenaire = TypePartenaire.BLANCHISSERIE
    est_interne: bool = False
    contact: str = Field("", max_length=120)
    telephone: str = Field(min_length=6, max_length=30)
    quartier: str = Field("", max_length=160)
    delai_jours: int = Field(2, ge=0, le=14)
    capacite_pieces_jour: int | None = Field(None, ge=1, le=100_000)
    mode_tarif: ModeTarif = ModeTarif.PIECE
    tarifs: Tarifs = Field(default_factory=dict)
    tarif_kg: Prix | None = None
    hygiene_verifiee_le: date | None = None
    notes: str = Field("", max_length=2000)
    est_actif: bool = True


class NouveauPartenaire(_ChampsPartenaire):
    @model_validator(mode="after")
    def _tarif_kg(self) -> Self:
        if self.mode_tarif == ModeTarif.KG and self.tarif_kg is None:
            raise ValueError("Indiquez le prix au kilo de ce partenaire")
        return self


class ModificationPartenaire(BaseModel):
    nom: str | None = Field(None, min_length=2, max_length=120)
    type: TypePartenaire | None = None
    est_interne: bool | None = None
    contact: str | None = Field(None, max_length=120)
    telephone: str | None = Field(None, min_length=6, max_length=30)
    quartier: str | None = Field(None, max_length=160)
    delai_jours: int | None = Field(None, ge=0, le=14)
    capacite_pieces_jour: int | None = Field(None, ge=1, le=100_000)
    mode_tarif: ModeTarif | None = None
    tarifs: Tarifs | None = None
    tarif_kg: Prix | None = None
    hygiene_verifiee_le: date | None = None
    notes: str | None = Field(None, max_length=2000)
    est_actif: bool | None = None


class PartenaireVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nom: str
    type: TypePartenaire
    est_interne: bool
    contact: str
    telephone: str
    quartier: str
    delai_jours: int
    capacite_pieces_jour: int | None
    mode_tarif: ModeTarif
    tarifs: dict[str, int]
    tarif_kg: int | None
    hygiene_verifiee_le: date | None
    notes: str
    est_actif: bool
    a_un_lien: bool = False
    cree_le: datetime


class PartenaireResume(BaseModel):
    """Ce que voit l'équipe de terrain : où déposer le linge, qui appeler."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nom: str
    type: TypePartenaire
    est_interne: bool
    contact: str
    telephone: str
    quartier: str
    delai_jours: int
    pesee_requise: bool
    hygiene_verifiee: bool


# --- Contrats ---------------------------------------------------------------------------------


def _position(valeur: str) -> str:
    """Un lien de carte (https) ou « latitude, longitude » : rien d'autre ne s'ouvre."""
    valeur = valeur.strip()
    if valeur and not re.fullmatch(
        r"https://\S+|-?\d{1,2}(\.\d+)?\s*,\s*-?\d{1,3}(\.\d+)?", valeur
    ):
        raise ValueError("Collez le lien de la carte, ou « latitude, longitude »")
    return valeur


PositionCarte = Annotated[str, Field(max_length=300), AfterValidator(_position)]


def _jours_tries(jours: list[int]) -> list[int]:
    if any(not 1 <= jour <= 7 for jour in jours):
        raise ValueError("Jours de 1 (lundi) à 7 (dimanche)")
    return sorted(set(jours))


class _ChampsContrat(BaseModel):
    structure: str = Field(min_length=2, max_length=160)
    type_structure: TypeStructure
    contact: str = Field(min_length=2, max_length=120)
    telephone: str = Field(min_length=6, max_length=30)
    adresse: str = Field(min_length=5, max_length=300)
    partenaire_id: UUID | None = None
    jours_collecte: list[int] = Field(default_factory=list, max_length=7)
    delai_retour_jours: int = Field(3, ge=1, le=14)
    formule: Formule = Formule.PIECE
    tarifs: Tarifs = Field(default_factory=dict)
    forfait_mensuel: int | None = Field(None, ge=0, le=100_000_000)
    pieces_incluses: int | None = Field(None, ge=0, le=1_000_000)
    prix_piece_supplementaire: Prix | None = None
    forfait_au_prorata: bool = True
    cout_passage: Prix | None = None
    position_carte: PositionCarte = ""
    sms_actifs: bool = True
    debut_le: date
    fin_le: date | None = None
    notes: str = Field("", max_length=2000)

    @field_validator("jours_collecte")
    @classmethod
    def _jours(cls, jours: list[int]) -> list[int]:
        return _jours_tries(jours)


class NouveauContrat(_ChampsContrat):
    demande_id: UUID | None = Field(None, description="La demande qui devient ce contrat")

    @model_validator(mode="after")
    def _coherent(self) -> Self:
        verifier_contrat(self.formule, self.forfait_mensuel, self.debut_le, self.fin_le)
        return self


def verifier_contrat(
    formule: Formule | str, forfait: int | None, debut: date, fin: date | None
) -> None:
    if formule == Formule.FORFAIT and forfait is None:
        raise ValueError("Indiquez le montant du forfait mensuel")
    if fin is not None and fin < debut:
        raise ValueError("La fin du contrat précède son début")


class ModificationContrat(BaseModel):
    statut: StatutContrat | None = None
    structure: str | None = Field(None, min_length=2, max_length=160)
    type_structure: TypeStructure | None = None
    contact: str | None = Field(None, min_length=2, max_length=120)
    telephone: str | None = Field(None, min_length=6, max_length=30)
    adresse: str | None = Field(None, min_length=5, max_length=300)
    partenaire_id: UUID | None = None
    jours_collecte: list[int] | None = Field(None, max_length=7)
    delai_retour_jours: int | None = Field(None, ge=1, le=14)
    formule: Formule | None = None
    tarifs: Tarifs | None = None
    forfait_mensuel: int | None = Field(None, ge=0, le=100_000_000)
    pieces_incluses: int | None = Field(None, ge=0, le=1_000_000)
    prix_piece_supplementaire: Prix | None = None
    forfait_au_prorata: bool | None = None
    cout_passage: Prix | None = None
    position_carte: PositionCarte | None = None
    sms_actifs: bool | None = None
    debut_le: date | None = None
    fin_le: date | None = None
    notes: str | None = Field(None, max_length=2000)

    @field_validator("jours_collecte")
    @classmethod
    def _jours(cls, jours: list[int] | None) -> list[int] | None:
        return None if jours is None else _jours_tries(jours)


class ContratResume(BaseModel):
    """Le contrat vu de la tournée : où aller, qui appeler, quand revenir. Sans les prix."""

    id: UUID
    reference: str
    structure: str
    type_structure: TypeStructure
    contact: str
    telephone: str
    adresse: str
    jours_collecte: list[int]
    libelle_jours: str
    delai_retour_jours: int
    position_carte: str
    partenaire: PartenaireResume | None


class ContratVue(ContratResume):
    service: Service
    statut: StatutContrat
    formule: Formule
    tarifs: dict[str, int]
    forfait_mensuel: int | None
    pieces_incluses: int | None
    prix_piece_supplementaire: int | None
    forfait_au_prorata: bool
    cout_passage: int | None
    sms_actifs: bool
    debut_le: date
    fin_le: date | None
    notes: str
    demande_reference: str | None
    messages_a_lire: int = 0
    cree_le: datetime


# --- Collectes --------------------------------------------------------------------------------


class LigneComptee(BaseModel):
    article: Article
    precision: str = Field("", max_length=80, description="Pour « autre » : nappes, tabliers…")
    quantite: int = Field(ge=0, le=10_000)

    @field_validator("precision")
    @classmethod
    def _propre(cls, precision: str) -> str:
        return " ".join(precision.split())


def _lignes_distinctes(lignes: list[LigneComptee]) -> list[LigneComptee]:
    vues: set[tuple[Article, str]] = set()
    for ligne in lignes:
        cle = (ligne.article, ligne.precision.lower())
        if cle in vues:
            raise ValueError("Chaque article ne se compte qu'une fois")
        if ligne.article == Article.AUTRE and not ligne.precision:
            raise ValueError("Précisez la pièce comptée en « autre »")
        vues.add(cle)
    return lignes


def _signature(valeur: str) -> str:
    """Un petit PNG dessiné au doigt, en base64 (« data:image/png;base64,… »)."""
    if not valeur:
        return ""
    entete, _, contenu = valeur.partition(",")
    try:
        image = base64.b64decode(contenu, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Signature illisible") from exc
    if entete != "data:image/png;base64" or not image.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Signature illisible")
    return valeur


class SaisieTerrain(BaseModel):
    """Ce que le téléphone ajoute à chaque saisie, pour le travail sans réseau."""

    cle: UUID | None = Field(None, description="Même clé, même saisie : un renvoi ne recompte pas")
    fait_le: AwareDatetime | None = Field(
        None, description="Heure du geste, si l'envoi a attendu le réseau (7 jours au plus)"
    )


class SaisieSignee(SaisieTerrain):
    signature: Annotated[str, Field(max_length=120_000), AfterValidator(_signature)] = ""


class Enlevement(SaisieSignee):
    contrat_id: UUID
    jour: date | None = Field(None, description="Jour de la collecte ; par défaut aujourd'hui")
    lignes: list[LigneComptee] = Field(min_length=1, max_length=30)
    sacs: int | None = Field(None, ge=0, le=500)
    remis_par: str = Field(min_length=2, max_length=120, description="Qui a remis le linge")
    observations: str = Field("", max_length=1000)

    @field_validator("lignes")
    @classmethod
    def _lignes(cls, lignes: list[LigneComptee]) -> list[LigneComptee]:
        if not any(ligne.quantite for ligne in lignes):
            raise ValueError("Aucune pièce comptée : annulez plutôt le passage")
        return _lignes_distinctes(lignes)


class Depot(SaisieTerrain):
    partenaire_id: UUID | None = Field(None, description="Par défaut, celui du contrat")
    poids_kg: float | None = Field(None, gt=0, le=9_999)


class Retour(SaisieSignee):
    lignes: list[LigneComptee] = Field(min_length=1, max_length=30)
    recu_par: str = Field(min_length=2, max_length=120, description="Qui a reçu le linge")
    observations: str = Field("", max_length=1000)

    @field_validator("lignes")
    @classmethod
    def _lignes(cls, lignes: list[LigneComptee]) -> list[LigneComptee]:
        return _lignes_distinctes(lignes)


class CorrectionRetour(BaseModel):
    lignes: list[LigneComptee] = Field(min_length=1, max_length=30)
    motif: str = Field(min_length=3, max_length=200)

    @field_validator("lignes")
    @classmethod
    def _lignes(cls, lignes: list[LigneComptee]) -> list[LigneComptee]:
        return _lignes_distinctes(lignes)


class NouveauReglement(BaseModel):
    ligne_id: UUID
    issue: IssueManquant
    quantite: int = Field(ge=1, le=10_000)
    montant: int | None = Field(None, ge=0, le=100_000_000)
    note: str = Field("", max_length=200)

    @model_validator(mode="after")
    def _montant(self) -> Self:
        if (self.issue == IssueManquant.REMBOURSEE) != (self.montant is not None):
            raise ValueError("Le montant s'indique pour un remboursement, et seulement là")
        return self


class ReglementVue(BaseModel):
    id: UUID
    libelle_article: str
    issue: IssueManquant
    libelle_issue: str
    quantite: int
    montant: int | None
    note: str
    cree_le: datetime


class Annulation(BaseModel):
    motif: str = Field(min_length=3, max_length=200)


class AnnulationPassage(Annulation):
    contrat_id: UUID
    jour: date


class Rattrapage(BaseModel):
    contrat_id: UUID
    jour: date = Field(description="Le passage oublié")
    nouveau_jour: date | None = Field(None, description="Par défaut aujourd'hui")


class OrdreTournee(BaseModel):
    contrats: list[UUID] = Field(min_length=1, max_length=200)


class CollectePonctuelle(BaseModel):
    contrat_id: UUID
    prevue_le: date
    observations: str = Field("", max_length=1000)


class LigneVue(BaseModel):
    id: UUID
    article: Article
    precision: str
    libelle: str
    quantite_enlevee: int
    quantite_rendue: int | None
    ecart: int | None  # rendues moins enlevées : négatif, des pièces manquent
    a_regler: int  # manquantes, ni retrouvées, ni remplacées, ni remboursées


class CollecteVue(BaseModel):
    id: UUID
    reference: str
    statut: StatutCollecte
    libelle_statut: str
    prevue_le: date
    retour_prevu_le: date | None
    en_retard: bool
    enlevee_le: datetime | None
    deposee_le: datetime | None
    prete_le: datetime | None
    rendue_le: datetime | None
    annulee_le: datetime | None
    sacs: int | None
    poids_kg: float | None
    remis_par: str
    recu_par: str
    observations: str
    observations_retour: str
    motif_annulation: str
    contrat: ContratResume
    partenaire: PartenaireResume | None
    lignes: list[LigneVue]
    pieces_enlevees: int
    pieces_rendues: int | None
    pieces_manquantes: int | None
    pieces_a_regler: int
    signatures: list[str]  # « enlevement », « retour »


class EtatMessage(BaseModel):
    """Le message de ce bon à la structure : est-il vraiment parti ?"""

    etat: Literal["aucun", "coupe", "non_branche", "en_attente", "envoye", "echec"]
    texte: str = ""
    whatsapp: str = ""


class PageCollectes(BaseModel):
    elements: list[CollecteVue]
    total: int


class Passage(BaseModel):
    """Un arrêt de la tournée : la structure, et ce qui a été fait (rien encore : à enlever)."""

    contrat: ContratResume
    collecte: CollecteVue | None
    au_calendrier: bool  # sinon, collecte ponctuelle demandée par la structure


class PassageOublie(BaseModel):
    """Un passage du calendrier, ou une collecte demandée, resté sans suite."""

    contrat: ContratResume
    jour: date
    libelle_jour: str


class Tournee(BaseModel):
    jour: date
    libelle_jour: str
    ferie: str | None = None
    oublies: list[PassageOublie] = Field(default_factory=list)
    passages: list[Passage]
    a_deposer: list[CollecteVue]
    a_rendre: list[CollecteVue]


# --- Relevés ----------------------------------------------------------------------------------


class LigneReleve(BaseModel):
    article: Article
    libelle: str
    prix_unitaire: int | None  # vide : forfait, ou prix à fixer dans le contrat
    enlevees: int
    rendues: int
    manquantes: int
    montant: int


class CollecteReleve(BaseModel):
    reference: str
    enlevee_le: date
    rendue_le: date
    pieces_enlevees: int
    pieces_rendues: int


class Releve(BaseModel):
    mois: str
    libelle_mois: str
    contrat: ContratVue
    collectes: list[CollecteReleve]
    lignes: list[LigneReleve]
    pieces_enlevees: int
    pieces_rendues: int
    pieces_manquantes: int
    forfait: int | None
    jours_dus: int | None  # forfait : jours comptés, sur ceux du mois
    jours_du_mois: int
    pieces_supplementaires: int
    montant_supplement: int
    total: int
    prix_manquants: bool  # des articles sans prix au contrat : à fixer avant d'envoyer
    # Pour l'équipe seulement : jamais imprimé sur le relevé envoyé à la structure.
    cout_partenaires: int
    cout_incomplet: bool


class PaiementVue(BaseModel):
    id: UUID
    montant: int
    moyen: MoyenPaiement
    libelle_moyen: str
    recu_le: date
    reference: str
    annule: bool
    motif_annulation: str


EtatFacture = Literal["a_payer", "en_partie", "en_retard", "payee", "annulee"]


class FactureVue(BaseModel):
    reference: str
    contrat_reference: str
    structure: str
    mois: str
    libelle_mois: str
    montant: int
    paye: int
    reste: int
    etat: EtatFacture
    libelle_etat: str
    emise_le: datetime
    echeance_le: date
    envoyee_le: datetime | None
    motif_annulation: str
    paiements: list[PaiementVue]


class FacturesImpayees(BaseModel):
    factures: list[FactureVue]
    reste: int
    en_retard: int


class EnvoiFacture(BaseModel):
    """Le lien de la facture, donné une seule fois, et le message tout prêt pour WhatsApp."""

    facture: FactureVue
    lien: str
    whatsapp: str
    sms_envoye: bool


class EnvoiDuMois(BaseModel):
    envois: list[EnvoiFacture]
    deja_envoyees: int
    refus: list[str]  # « CT-103, Clinique … : des prix manquent au contrat »


class NouveauPaiement(BaseModel):
    montant: int = Field(ge=1, le=1_000_000_000)
    moyen: MoyenPaiement
    recu_le: date
    reference: str = Field("", max_length=80)


class FactureStructure(BaseModel):
    """La facture vue par la structure, depuis son lien."""

    reference: str
    libelle_mois: str
    structure: str
    montant: int
    paye: int
    reste: int
    etat: EtatFacture
    libelle_etat: str
    echeance_le: date


class SyntheseContrat(BaseModel):
    reference: str
    structure: str
    formule: Formule
    collectes: int
    pieces_rendues: int
    pieces_manquantes: int
    chiffre: int
    cout: int
    marge: int
    passages: int
    cout_tournee: int | None  # essence et temps ; vide : le coût d'un passage n'est pas réglé
    marge_nette: int | None
    jours_dus: int | None
    jours_du_mois: int
    facture: FactureVue | None = None
    cout_incomplet: bool
    prix_manquants: bool


class SynthesePartenaire(BaseModel):
    id: UUID
    nom: str
    mode_tarif: ModeTarif
    collectes: int
    pieces: int
    poids_kg: float
    cout: int
    cout_incomplet: bool


class Synthese(BaseModel):
    mois: str
    libelle_mois: str
    contrats: list[SyntheseContrat]
    partenaires: list[SynthesePartenaire]
    chiffre: int
    cout: int
    marge: int
    cout_tournee: int | None
    marge_nette: int | None
    mois_fini: bool  # les factures s'émettent une fois le mois fini
    pieces_rendues: int
    pieces_manquantes: int
    en_cours: int  # pièces sorties des structures et pas encore rendues, à ce jour


# --- Lien de la structure, écran du partenaire --------------------------------------------------


class LigneSuivi(BaseModel):
    libelle: str
    enlevees: int
    rendues: int | None
    a_regler: int
    reglements: list[str]  # « 1 remplacée »


class CollecteSuivi(BaseModel):
    reference: str
    libelle_statut: str
    prevue_le: date
    retour_prevu_le: date | None
    rendue_le: date | None
    en_retard: bool
    pieces_enlevees: int
    pieces_rendues: int | None
    pieces_a_regler: int
    lignes: list[LigneSuivi]


class Suivi(BaseModel):
    reference: str
    structure: str
    suspendu: bool
    libelle_jours: str
    prochain_passage: date | None
    pieces_dehors: int
    collectes: list[CollecteSuivi]
    factures: list[FactureStructure]
    regle_pieces_perdues: str


class LienSecret(BaseModel):
    lien: str
    whatsapp: str
    sms_envoye: bool


class LignePartenaire(BaseModel):
    libelle: str
    quantite: int


class CollectePartenaire(BaseModel):
    reference: str
    marque: str  # la marque du linge : référence du contrat, jamais le nom de la structure
    deposee_le: datetime | None
    attendue_le: date | None
    prete: bool
    sacs: int | None
    poids_kg: float | None
    observations: str
    lignes: list[LignePartenaire]


class MoisPartenaire(BaseModel):
    mois: str
    libelle_mois: str
    collectes: int
    pieces: int
    poids_kg: float
    montant: int
    incomplet: bool


class EspacePartenaire(BaseModel):
    nom: str
    collectes: list[CollectePartenaire]
    mois: list[MoisPartenaire]


# --- Réglages, équipe, ce qui attend -------------------------------------------------------------


class ReglagesVue(BaseModel):
    coordonnees: str
    mentions_legales: str
    delai_paiement_jours: int
    cout_passage: int | None
    regle_pieces_perdues: str
    delai_piece_perdue_jours: int | None
    second_code_exige: bool
    second_code_exige_par_le_serveur: bool
    sms_branches: bool
    telephones_equipe: int


class ModificationReglages(BaseModel):
    coordonnees: str = Field("", max_length=400)
    mentions_legales: str = Field("", max_length=400)
    delai_paiement_jours: int = Field(30, ge=0, le=180)
    cout_passage: Prix | None = None
    regle_pieces_perdues: str = Field("", max_length=600)
    delai_piece_perdue_jours: int | None = Field(None, ge=1, le=180)


class ExigenceSecondCode(BaseModel):
    exige: bool


class JourFerieVue(BaseModel):
    jour: date
    nom: str
    saisi: bool  # saisi par la gestion : se retire ; sinon, date fixe


class NouveauJourFerie(BaseModel):
    jour: date
    nom: str = Field(min_length=2, max_length=80)


class MembreVue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    nom: str
    telephone: str
    role: RoleMembre


class NouveauMembre(BaseModel):
    telephone: str = Field(min_length=6, max_length=30)
    role: RoleMembre


class MessagesALire(BaseModel):
    reference: str
    structure: str
    nombre: int


class PointOuverture(BaseModel):
    """Ce qu'il faut avoir réglé avant de vrais clients."""

    titre: str
    fait: bool
    detail: str
    lien: str = ""


class ATraiter(BaseModel):
    messages: list[MessagesALire]
    pieces_a_regler: int
    factures_en_retard: int
    reste_en_retard: int
    ouverture: list[PointOuverture]


# --- Projets du studio --------------------------------------------------------------------------


class NouveauProjet(BaseModel):
    demande_reference: str = Field(max_length=20)
    offre: str = Field(min_length=10, max_length=4000)
    montant: int = Field(ge=0, le=100_000_000)


class ModificationProjet(BaseModel):
    offre: str | None = Field(None, min_length=10, max_length=4000)
    montant: int | None = Field(None, ge=0, le=100_000_000)
    contact: str | None = Field(None, min_length=2, max_length=120)
    telephone: str | None = Field(None, min_length=6, max_length=30)


def _lien_https(valeur: str) -> str:
    valeur = valeur.strip()
    if valeur and not re.fullmatch(r"https://\S+", valeur):
        raise ValueError("Collez un lien qui commence par https://")
    return valeur


LienVisuel = Annotated[str, Field(max_length=500), AfterValidator(_lien_https)]


class SaisiePublication(BaseModel):
    prevue_le: date
    canal: Canal
    texte: str = Field(min_length=3, max_length=3000)
    lien_visuel: LienVisuel = ""


class PublicationVue(BaseModel):
    id: UUID
    prevue_le: date
    libelle_jour: str
    canal: Canal
    libelle_canal: str
    texte: str
    lien_visuel: str
    statut: StatutPublication
    libelle_statut: str
    remarque: str
    decidee_le: datetime | None
    decidee_par: str
    publiee_le: date | None
    version: datetime  # l'accord porte sur ce texte-là


class SaisieBilan(BaseModel):
    abonnes: int | None = Field(None, ge=0, le=100_000_000)
    messages_recus: int | None = Field(None, ge=0, le=1_000_000)
    commentaire: str = Field("", max_length=2000)


class BilanVue(BaseModel):
    mois: str
    libelle_mois: str
    publications: int
    abonnes: int | None
    messages_recus: int | None
    commentaire: str


class ProjetResume(BaseModel):
    reference: str
    structure: str
    libelle_service: str
    statut: StatutProjet
    libelle_statut: str
    montant: int
    forme: Forme
    libelle_forme: str
    a_valider: int
    a_revoir: int


class ProjetVue(ProjetResume):
    contact: str
    offre: str
    envoyee_le: datetime | None
    reponse_le: datetime | None
    reponse_par: str
    remarque: str
    aucun_patient: str
    publications: list[PublicationVue]
    bilans: list[BilanVue]


class ProjetEquipe(ProjetVue):
    telephone: str
    demande_reference: str | None


class ReponseOffre(BaseModel):
    accepte: bool
    nom: str = Field(min_length=2, max_length=120, description="Nom et fonction")
    remarque: str = Field("", max_length=1000)


class DecisionPublication(BaseModel):
    valide: bool
    nom: str = Field(min_length=2, max_length=120)
    remarque: str = Field("", max_length=1000)
    version: datetime

    @model_validator(mode="after")
    def _dire_quoi_revoir(self) -> Self:
        if not self.valide and len(self.remarque.strip()) < 3:
            raise ValueError("Dites ce qu'il faut revoir")
        return self


class EnvoiAccords(BaseModel):
    nombre: int
    whatsapp: str
    sms_envoye: bool
