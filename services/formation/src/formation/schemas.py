"""Ce que l'API reçoit et rend. Une bonne réponse ne sort que par `Correction` et, pour l'équipe,
par `QuestionEquipe`."""

from datetime import date, datetime
from typing import Annotated, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from formation.models import (
    MoyenPaiement,
    RoleMembre,
    StatutInscription,
    StatutProposition,
    TypeSerie,
)

NOTICE_VERSION = "2026-12-2"


def _texte(minimum: int, maximum: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=minimum, max_length=maximum)


Choix = Annotated[str, _texte(1, 300)]
LienTelegram = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^(https://t\.me/[A-Za-z0-9_+/-]{3,150})?$"),
]


class Vue(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class NouvellePromotion(BaseModel):
    ecole: Annotated[str, _texte(2, 160)]
    filiere: Annotated[str, _texte(2, 120)]
    annee: int = Field(ge=1, le=3)
    classe: Annotated[str, _texte(0, 60)] = ""
    lien_telegram: LienTelegram = ""


Fcfa = Annotated[int, Field(ge=0, le=100_000_000)]


class NouveauPack(BaseModel):
    titre: Annotated[str, _texte(3, 120)]
    filiere: Annotated[str, _texte(2, 120)]
    annee: int = Field(ge=1, le=3)
    description: Annotated[str, _texte(0, 1000)] = ""
    prix_fcfa: Fcfa
    duree_jours: int = Field(ge=1, le=730)
    comment_payer: Annotated[str, _texte(0, 1000)] = ""


class ModificationPack(BaseModel):
    """Un nouveau prix ou une nouvelle durée vaut pour les paiements suivants."""

    titre: Annotated[str, _texte(3, 120)] | None = None
    description: Annotated[str, _texte(0, 1000)] | None = None
    prix_fcfa: Fcfa | None = None
    duree_jours: int | None = Field(default=None, ge=1, le=730)
    comment_payer: Annotated[str, _texte(0, 1000)] | None = None
    est_ouverte: bool | None = None


class ModificationPromotion(BaseModel):
    lien_telegram: LienTelegram | None = None
    est_ouverte: bool | None = None


class PromotionVue(Vue):
    id: UUID
    ecole: str
    filiere: str
    annee: int
    classe: str
    genre: str
    titre: str


class PackVue(Vue):
    """La vitrine : visible sans compte."""

    id: UUID
    titre: str
    filiere: str
    annee: int
    description: str
    prix_fcfa: int
    duree_jours: int
    examens: int = 0
    questions: int = 0
    extraits: int = 0


class PromotionEquipe(PromotionVue):
    description: str
    prix_fcfa: int | None
    duree_jours: int | None
    comment_payer: str
    abonnement_id: UUID | None
    code: str
    lien_telegram: str
    est_ouverte: bool
    en_attente: int = 0
    acceptes: int = 0


class DemandeInscription(BaseModel):
    code: Annotated[str, _texte(4, 20)]
    pseudonyme: Annotated[str, _texte(2, 40)]
    accepte_notice: bool


class DemandePack(BaseModel):
    pseudonyme: Annotated[str, _texte(2, 40)]
    accepte_notice: bool


class InscriptionVue(BaseModel):
    id: UUID
    statut: str
    matricule: str | None
    pseudonyme: str
    promotion: PromotionVue
    lien_telegram: str  # vide tant que l'inscription n'est pas acceptée
    acces: str  # ouvert | ferme | expire | en_pause
    expire_le: datetime | None
    prix_fcfa: int | None
    comment_payer: str


class InscriptionEquipe(Vue):
    id: UUID
    nom: str
    pseudonyme: str
    statut: str
    matricule: str | None
    cree_le: datetime
    expire_le: datetime | None


class DecisionInscription(BaseModel):
    statut: StatutInscription


class NouveauPaiement(BaseModel):
    montant_fcfa: Fcfa
    moyen: MoyenPaiement
    reference: Annotated[str, _texte(0, 80)] = ""

    @model_validator(mode="after")
    def _coherent(self) -> Self:
        if (self.moyen == MoyenPaiement.OFFERT) != (self.montant_fcfa == 0):
            raise ValueError("Un accès offert vaut 0 FCFA ; un paiement, plus de 0")
        return self


class PaiementVue(Vue):
    id: UUID
    inscription_id: UUID | None
    montant_fcfa: int
    moyen: str
    reference: str
    jours: int
    enregistre_le: datetime
    annule_le: datetime | None


class SaisieAbonnement(BaseModel):
    ecole: Annotated[str, _texte(2, 160)]
    places: int = Field(ge=1, le=20_000)
    prix_par_etudiant_fcfa: Fcfa
    fin: date
    note: Annotated[str, _texte(0, 1000)] = ""


class ResponsableVue(Vue):
    id: UUID
    nom: str
    cree_le: datetime


class AbonnementVue(BaseModel):
    id: UUID
    ecole: str
    places: int
    places_prises: int
    prix_par_etudiant_fcfa: int
    fin: date
    en_cours: bool
    note: str
    code_responsable: str | None
    attendu_fcfa: int
    recu_fcfa: int
    promotions: list[PromotionVue]
    responsables: list[ResponsableVue]
    paiements: list[PaiementVue]


class RattachementClasse(BaseModel):
    abonnement_id: UUID | None


class CodeEcole(BaseModel):
    code: Annotated[str, _texte(4, 20)]


class ClasseEcole(PromotionVue):
    acceptes: int


class EcoleVue(BaseModel):
    """Ce que voit la personne désignée par l'école : ni prix, ni paiements."""

    id: UUID
    ecole: str
    places: int
    places_prises: int
    fin: date
    en_cours: bool
    promotions: list[ClasseEcole]


class QuestionSaisie(BaseModel):
    enonce: Annotated[str, _texte(5, 1000)]
    choix: list[Choix] = Field(min_length=2, max_length=6)
    bonnes: list[int] = Field(min_length=1)
    explication: Annotated[str, _texte(0, 1000)] = ""

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        if len(set(self.choix)) != len(self.choix):
            raise ValueError("Deux choix sont identiques")
        self.bonnes = sorted(set(self.bonnes))
        if self.bonnes[0] < 0 or self.bonnes[-1] >= len(self.choix):
            raise ValueError("Une bonne réponse ne correspond à aucun choix")
        return self


class SaisieSerie(BaseModel):
    type: TypeSerie
    titre: Annotated[str, _texte(3, 160)]
    consigne: Annotated[str, _texte(0, 1000)] = ""
    ouvre_le: AwareDatetime
    ferme_le: AwareDatetime | None = None
    secondes_par_question: int | None = Field(default=None, ge=10, le=600)
    duree_minutes: int | None = Field(default=None, ge=5, le=300)
    est_mensuelle: bool = False
    est_libre: bool = False
    questions: list[QuestionSaisie] = Field(default=[], max_length=100)

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        if self.type == TypeSerie.QUIZ:
            if self.ferme_le is None or self.secondes_par_question is None:
                raise ValueError("Un quiz demande une fermeture et un temps par question")
        else:
            self.secondes_par_question = None
        if self.type == TypeSerie.EXAMEN:
            if self.duree_minutes is None:
                raise ValueError("Un examen blanc demande une durée")
        else:
            self.duree_minutes = None
        if self.ferme_le and self.ferme_le <= self.ouvre_le:
            raise ValueError("La fermeture vient après l'ouverture")
        return self


class QuestionEquipe(Vue):
    id: UUID
    enonce: str
    choix: list[str]
    bonnes: list[int]
    explication: str


class SerieResume(Vue):
    id: UUID
    type: str
    titre: str
    consigne: str
    ouvre_le: datetime
    ferme_le: datetime | None
    secondes_par_question: int | None
    duree_minutes: int | None
    est_mensuelle: bool
    est_libre: bool


class SerieEquipe(SerieResume):
    promotion_id: UUID
    statut: str
    relue_par: str
    relue_le: datetime | None
    questions: list[QuestionEquipe]


class Publication(BaseModel):
    serie: SerieEquipe
    prevenus_par_telegram: int


class SerieEtudiant(SerieResume):
    nombre_questions: int
    etat: str  # a_venir | ouverte | commencee | terminee | fermee | verrouillee
    score: int | None = None  # pour un quiz, après la fermeture seulement
    meilleur_score: int | None = None


class QuestionServie(BaseModel):
    id: UUID
    rang: int
    enonce: str
    choix: list[str]
    plusieurs: bool
    secondes_restantes: float | None


class Correction(BaseModel):
    question_id: UUID
    enonce: str
    choix: list[str]
    bonnes: list[int]
    explication: str
    votre_choix: list[int]
    correcte: bool
    hors_delai: bool


class Avancement(BaseModel):
    """Où en est la tentative : la question à faire, ou la fin."""

    serie: SerieResume
    total: int
    faites: int
    question: QuestionServie | None
    terminee: bool
    score: int | None = None
    correction: Correction | None = None  # exercice : celle de la réponse qui vient d'arriver


class EnvoiReponse(BaseModel):
    question_id: UUID
    choix: list[int] = Field(max_length=6)


class QuestionExamen(BaseModel):
    id: UUID
    enonce: str
    choix: list[str]
    plusieurs: bool
    choisis: list[int]


class CopieExamen(BaseModel):
    """Toute la copie : les réponses déjà enregistrées et le temps qui reste. Rendue, elle se vide
    de ses questions ; la correction se lit par `Resultat`."""

    serie: SerieResume
    total: int
    questions: list[QuestionExamen]
    secondes_restantes: float
    terminee: bool
    score: int | None
    se_refait: bool


class QuestionRevision(BaseModel):
    id: UUID
    enonce: str
    choix: list[str]
    plusieurs: bool


class EtatRevision(BaseModel):
    a_revoir: int  # dues maintenant
    nouvelles: int  # jamais vues en révision
    acquises: int  # justes au moins trois fois de suite
    total: int
    prochaine_le: datetime | None  # quand il n'y a plus rien à faire
    question: QuestionRevision | None


class CorrectionRevision(BaseModel):
    correction: Correction
    revoir_le: datetime


class Resultat(BaseModel):
    serie: SerieResume
    total: int
    score: int
    corrections: list[Correction]


class LigneClassement(BaseModel):
    rang: int
    pseudonyme: str
    points: int
    quiz_faits: int
    duree_ms: int
    vous: bool


class Classement(BaseModel):
    quiz_comptes: int
    lignes: list[LigneClassement]


class CopieSerie(BaseModel):
    promotion_id: UUID


class SaisieExpose(BaseModel):
    titre: Annotated[str, _texte(3, 160)]
    consigne: Annotated[str, _texte(0, 1000)] = ""
    lieu: Annotated[str, _texte(0, 160)] = ""
    prevu_le: AwareDatetime
    support: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^(https://\S+)?$")
    ] = ""
    orateurs: list[UUID] = Field(default=[], max_length=10)  # inscriptions


class NoteExpose(BaseModel):
    note: int | None = Field(ge=0, le=20)
    appreciation: Annotated[str, _texte(0, 1000)] = ""


class OrateurVue(BaseModel):
    inscription_id: UUID
    pseudonyme: str
    nom: str = ""  # rempli pour la gestion seulement


class ExposeVue(BaseModel):
    id: UUID
    titre: str
    consigne: str
    lieu: str
    prevu_le: datetime
    support: str
    orateurs: list[OrateurVue]
    est_orateur: bool = False
    note: int | None = None  # pour la gestion et les orateurs seulement
    appreciation: str = ""


class PropositionVue(Vue):
    id: UUID
    enonce: str
    choix: list[str]
    bonnes: list[int]
    explication: str
    statut: str
    motif: str
    cree_le: datetime


class PropositionEquipe(PropositionVue):
    pseudonyme: str


class DecisionProposition(BaseModel):
    statut: StatutProposition
    serie_id: UUID | None = None  # le brouillon où recopier la question retenue
    motif: Annotated[str, _texte(0, 300)] = ""

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        if self.statut == StatutProposition.EN_ATTENTE:
            raise ValueError("Retenez ou refusez cette question")
        if self.statut == StatutProposition.RETENUE and self.serie_id is None:
            raise ValueError("Choisissez le brouillon où ajouter la question")
        return self


class Progression(BaseModel):
    """Les quiz comptent une fois fermés ; la moyenne porte sur ceux que l'étudiant a passés."""

    exercices_faits: int
    exercices_total: int
    quiz_faits: int
    quiz_total: int
    moyenne_quiz: float | None  # sur 20
    examens_faits: int
    examens_total: int
    moyenne_examens: float | None  # sur 20, meilleure note de chaque examen blanc
    exposes_faits: int
    moyenne_exposes: float | None  # sur 20
    questions_retenues: int


class ProgressionEtudiant(Progression):
    matricule: str
    nom: str
    pseudonyme: str


class NouveauMembre(BaseModel):
    telephone: Annotated[str, _texte(6, 30)]
    role: RoleMembre


class MembreVue(Vue):
    id: UUID
    nom: str
    telephone: str
    role: str
    cree_le: datetime
