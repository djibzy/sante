"""Ce que l'API reçoit et rend. Une réponse est une projection écrite à la main : le numéro
d'Ordre et les photos ne sortent que par `DemandeEquipe`, lue par les modérateurs."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from professionnels.models import (
    EtatFormation,
    Metier,
    MotifSignalement,
    RoleMembre,
    StatutGroupe,
    StatutProfil,
    Theme,
    TypeAnnonce,
)
from socle.telephones import NumeroInvalide, normaliser_telephone

NOTICE_VERSION = "2026-12-29"


def _texte(minimum: int, maximum: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)


LienTelegram = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^(https://t\.me/[A-Za-z0-9_+/-]{3,150})?$"),
]


LienSite = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=300, pattern=r"^(https://[^\s<>\"]{4,})?$"),
]


def _telephone(valeur: str) -> str:
    try:
        return normaliser_telephone(valeur)
    except NumeroInvalide as exc:
        raise ValueError("Numéro de téléphone invalide") from exc


Telephone = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=30), AfterValidator(_telephone)
]


class Vue(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Le professionnel ---------------------------------------------------------------------------


class SaisieLieu(BaseModel):
    lieu_travail: Annotated[str, _texte(2, 160)]
    service: Annotated[str, _texte(0, 120)] = ""
    ville: Annotated[str, _texte(2, 80)]
    alertes_emploi: bool = False
    alertes_formation: bool = False


class SaisieDiplome(BaseModel):
    metier: Metier
    specialite: Annotated[str, _texte(0, 120)] = ""
    numero_ordre: Annotated[str, _texte(0, 40)] = ""


class SaisieDemande(SaisieLieu, SaisieDiplome):
    pass


class SaisieChangement(SaisieDiplome):
    nom: Annotated[str, _texte(2, 120)]


class SaisieDisponibilite(BaseModel):
    disponible: bool
    contact: Telephone | Literal[""] = ""


class ProfilVue(Vue):
    identifiant: str | None
    nom: str
    metier: str
    specialite: str
    lieu_travail: str
    service: str
    ville: str
    numero_ordre: str
    statut: str
    motif: str
    demande_le: datetime
    alertes_emploi: bool
    alertes_formation: bool
    disponible_le: datetime | None
    disponible_contact: str


class ChangementVue(Vue):
    nom: str
    metier: str
    specialite: str
    numero_ordre: str
    statut: str
    motif: str
    demande_le: datetime


class MonEspace(BaseModel):
    profil: ProfilVue | None
    changement: ChangementVue | None = None
    depots_ouverts: bool
    lien_telegram: str = ""


class CarteVue(BaseModel):
    """La carte à montrer. Le code mène à la page de vérification, qui interroge ce service : une
    carte recopiée après une suspension ne passe plus."""

    identifiant: str
    nom: str
    metier: str
    specialite: str
    lien: str
    qr: str  # image SVG, en adresse « data: »


class SaisieVerification(BaseModel):
    numero: Annotated[str, _texte(1, 30)]
    nom: Annotated[str, _texte(1, 120)]


class ResultatVerification(BaseModel):
    """Le même « non » pour un numéro inconnu, un autre nom ou un accès suspendu : la page ne
    permet ni de découvrir un nom, ni d'apprendre une suspension."""

    valable: bool
    metier: str = ""


class Notice(BaseModel):
    responsable: str
    contact: str
    depots_ouverts: bool
    photos_jours: int
    refus_jours: int
    disponible_jours: int
    inscrits_jours: int
    employeurs_ouverts: bool
    offres_en_cours: int  # le nombre seul : les offres restent entre membres


# --- Annonces -----------------------------------------------------------------------------------


class SaisieAnnonce(BaseModel):
    type: TypeAnnonce
    titre: Annotated[str, _texte(3, 160)]
    structure: Annotated[str, _texte(2, 160)]
    lieu: Annotated[str, _texte(2, 120)]
    description: Annotated[str, _texte(10, 4000)]
    contact: Annotated[str, _texte(4, 200)]
    contrat: Annotated[str, _texte(0, 60)] = ""
    cout_fcfa: int | None = Field(default=None, ge=0, le=100_000_000)
    debut_le: date | None = None
    date_limite: date | None = None
    metiers: list[Metier] = Field(default=[], max_length=len(Metier))
    # Formation seulement (professionnels.routes.annonces les vide pour un emploi).
    publique: bool = False
    theme: Theme | Literal[""] = ""
    ville: Annotated[str, _texte(0, 80)] = ""
    en_ligne: bool = False
    fin_le: date | None = None
    lien: LienSite = ""
    inscriptions_ouvertes: bool = True
    inscription_ici: bool = False

    @field_validator("metiers")
    @classmethod
    def _sans_doublon(cls, valeur: list[Metier]) -> list[Metier]:
        return [m for m in Metier if m in valeur]


class AnnonceVue(Vue):
    id: UUID
    type: str
    statut: str
    titre: str
    structure: str
    lieu: str
    description: str
    contact: str
    contrat: str
    cout_fcfa: int | None
    debut_le: date | None
    date_limite: date | None
    metiers: list[str]
    publique: bool
    theme: str
    ville: str
    en_ligne: bool
    fin_le: date | None
    lien: str
    inscriptions_ouvertes: bool
    inscription_ici: bool
    mise_en_avant_jusqu_au: date | None
    motif: str
    publiee_le: datetime | None
    gardee: bool = False  # par le membre qui lit
    inscrits: int = 0  # pour l'organisateur et la gestion


class AnnonceEquipe(AnnonceVue):
    auteur: str  # nom de la personne qui l'a proposée ; vide : l'équipe
    employeur: bool  # déposée par un employeur, sans diplôme vérifié


class SaisieMiseEnAvant(BaseModel):
    jusqu_au: date | None = None  # vide : l'arrêter


class SaisieInscription(BaseModel):
    nom: Annotated[str, _texte(2, 120)]
    telephone: Telephone
    precision: Annotated[str, _texte(0, 300)] = ""
    accepte: Literal[True]  # donner son nom et son numéro à l'organisateur


class InscritVue(Vue):
    nom: str
    telephone: str
    precision: str
    cree_le: datetime


class FormationPublique(BaseModel):
    """Ce que tout le monde lit dans le catalogue : jamais qui l'a proposée, ni la relecture."""

    id: UUID
    etat: EtatFormation
    titre: str
    structure: str
    theme: str
    ville: str
    en_ligne: bool
    lieu: str
    description: str
    contact: str
    lien: str
    cout_fcfa: int | None
    debut_le: date | None
    fin_le: date | None
    date_limite: date | None
    metiers: list[str]
    inscription_ici: bool
    mise_en_avant: bool  # place payée : l'écran le dit


class Refus(BaseModel):
    motif: Annotated[str, _texte(3, 300)]


# --- Canal --------------------------------------------------------------------------------------


class SaisieMessage(BaseModel):
    texte: Annotated[str, _texte(1, 2000)]
    sujet: Annotated[str, _texte(0, 120)] = ""
    salon: Metier | Literal[""] = ""
    reponse_a: UUID | None = None


class MessageVue(BaseModel):
    id: UUID
    auteur: str
    metier: str
    equipe: bool
    texte: str  # vide une fois retiré
    retire: bool
    le_mien: bool
    signale: bool  # vu par les modérateurs seuls
    cree_le: datetime


class DiscussionVue(MessageVue):
    sujet: str
    salon: str
    dernier_id: UUID  # à rendre dans « avant » pour lire la suite
    reponses: list[MessageVue]


# --- Groupes anonymes ---------------------------------------------------------------------------


class SaisieGroupe(BaseModel):
    nom: Annotated[str, _texte(3, 80)]
    description: Annotated[str, _texte(0, 300)] = ""


class SaisieGroupeEquipe(SaisieGroupe):
    statut: StatutGroupe = StatutGroupe.OUVERT


class GroupeVue(Vue):
    id: UUID
    nom: str
    description: str
    statut: str
    discussions: int = 0


class MesGroupes(BaseModel):
    groupes: list[GroupeVue]
    membres: int  # vérifiés : à peu de membres, on se devine
    exclu: bool
    exclu_jusqu_au: datetime | None
    exclu_motif: str
    metier_montrable: bool
    mois_gardes: int


class SaisieEquipeGroupe(BaseModel):
    texte: Annotated[str, _texte(1, 2000)]
    sujet: Annotated[str, _texte(0, 120)] = ""
    reponse_a: UUID | None = None


class SaisieMessageGroupe(SaisieEquipeGroupe):
    montrer_metier: bool = False
    sans_patient: Literal[True]  # confirmé à chaque message


class MessageGroupeVue(BaseModel):
    id: UUID
    rang: int
    equipe: bool
    metier: str
    texte: str  # vide s'il est retiré, ou masqué pour un membre
    retire: bool
    masque: bool
    le_mien: bool
    cree_le: datetime


class DiscussionGroupeVue(MessageGroupeVue):
    sujet: str
    dernier_id: UUID
    reponses: list[MessageGroupeVue]


class SaisieSignalement(BaseModel):
    motif: MotifSignalement


class SignaleGroupeVue(MessageGroupeVue):
    groupe: str
    motifs: list[str]


class SaisieExclusion(BaseModel):
    jours: Literal[7, 30] | None  # vide : sans fin
    motif: Annotated[str, _texte(3, 300)]


class ExclusionVue(Vue):
    id: UUID
    motif: str
    jusqu_au: datetime | None
    cree_le: datetime


# --- Équipe -------------------------------------------------------------------------------------


class DemandeResume(Vue):
    id: UUID
    nom: str
    metier: str
    ville: str
    lieu_travail: str
    statut: str
    identifiant: str | None
    demande_le: datetime
    changement: bool = False  # déjà vérifiée, elle envoie un nouveau diplôme


class Antecedent(BaseModel):
    statut: str
    le: datetime


class DemandeEquipe(DemandeResume):
    specialite: str
    service: str
    numero_ordre: str
    motif: str
    decide_le: datetime | None
    photos: list[UUID]
    photos_ouvertes: bool  # toutes, par la personne qui lit : condition pour valider
    antecedents: list[Antecedent]
    nouveau: ChangementVue | None


class Decision(BaseModel):
    statut: StatutProfil
    motif: Annotated[str, _texte(0, 300)] = ""


class DecisionChangement(BaseModel):
    accepter: bool
    motif: Annotated[str, _texte(0, 300)] = ""


class Attente(BaseModel):
    """Ce qui attend, par onglet ; zéro pour ce que la personne ne traite pas."""

    diplomes: int = 0
    signales: int = 0
    groupes: int = 0  # messages signalés et groupes proposés
    annonces: int = 0


class Regle(BaseModel):
    texte: str


class Disponible(Vue):
    nom: str
    metier: str
    specialite: str
    ville: str
    identifiant: str | None
    disponible_contact: str
    disponible_le: datetime


class Compte(BaseModel):
    cle: str
    nombre: int


class ChiffresAnnonces(BaseModel):
    publiees: int  # depuis le début
    en_ligne: int
    pourvues: int


class Chiffres(BaseModel):
    membres: int
    nouveaux_30_jours: int
    en_attente: int
    disponibles: int
    par_metier: list[Compte]
    par_ville: list[Compte]
    emplois: ChiffresAnnonces
    formations: ChiffresAnnonces


class ReglagesVue(Vue):
    depots_ouverts: bool = False
    lien_telegram: LienTelegram = ""
    responsable: Annotated[str, _texte(0, 160)] = ""
    contact: Annotated[str, _texte(0, 160)] = ""
    employeurs_ouverts: bool = False
    regle_verification: Annotated[str, _texte(0, 6000)] = ""


class LigneJournal(BaseModel):
    id: UUID
    le: datetime
    action: str
    acteur: str
    concerne: str
    precision: str  # le titre de l'annonce, la décision ou le rôle


class NouveauMembre(BaseModel):
    telephone: Annotated[str, _texte(6, 30)]
    role: RoleMembre


class MembreVue(Vue):
    id: UUID
    nom: str
    telephone: str
    role: str
    cree_le: datetime
