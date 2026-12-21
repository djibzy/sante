"""Ce que l'API reçoit et rend. Une bonne réponse ne sort que par `Correction` et, pour l'équipe,
par `QuestionEquipe`."""

from datetime import datetime
from typing import Annotated, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from formation.models import RoleMembre, StatutInscription, StatutProposition, TypeSerie

NOTICE_VERSION = "2026-12"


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


class ModificationPromotion(BaseModel):
    lien_telegram: LienTelegram | None = None
    est_ouverte: bool | None = None


class PromotionVue(Vue):
    id: UUID
    ecole: str
    filiere: str
    annee: int
    classe: str


class PromotionEquipe(PromotionVue):
    code: str
    lien_telegram: str
    est_ouverte: bool
    en_attente: int = 0
    acceptes: int = 0


class DemandeInscription(BaseModel):
    code: Annotated[str, _texte(4, 20)]
    pseudonyme: Annotated[str, _texte(2, 40)]
    accepte_notice: bool


class InscriptionVue(BaseModel):
    id: UUID
    statut: str
    matricule: str | None
    pseudonyme: str
    promotion: PromotionVue
    lien_telegram: str  # vide tant que l'inscription n'est pas acceptée


class InscriptionEquipe(Vue):
    id: UUID
    nom: str
    pseudonyme: str
    statut: str
    matricule: str | None
    cree_le: datetime


class DecisionInscription(BaseModel):
    statut: StatutInscription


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
    est_mensuelle: bool = False
    questions: list[QuestionSaisie] = Field(default=[], max_length=100)

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        if self.type == TypeSerie.QUIZ:
            if self.ferme_le is None or self.secondes_par_question is None:
                raise ValueError("Un quiz demande une fermeture et un temps par question")
        else:
            self.secondes_par_question = None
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
    est_mensuelle: bool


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
    etat: str  # a_venir | ouverte | commencee | terminee | fermee
    score: int | None = None  # pour un quiz, après la fermeture seulement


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
