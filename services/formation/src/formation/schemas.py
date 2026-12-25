"""Ce que l'API reçoit et rend. Une bonne réponse ne sort que par `Correction` et, pour l'équipe,
par `QuestionEquipe`."""

from datetime import date, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from formation.models import (
    GenreStaff,
    MoyenPaiement,
    RoleMembre,
    StatutInscription,
    StatutProposition,
    StatutStaff,
    TypeSerie,
)

NOTICE_VERSION = "2026-12-4"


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
    jours_parrainage: int | None = Field(default=None, ge=0, le=90)
    est_ouverte: bool | None = None


class ModificationPromotion(BaseModel):
    """École, filière, année et classe : pour une classe seulement."""

    ecole: Annotated[str, _texte(2, 160)] | None = None
    filiere: Annotated[str, _texte(2, 120)] | None = None
    annee: int | None = Field(default=None, ge=1, le=3)
    classe: Annotated[str, _texte(0, 60)] | None = None
    lien_telegram: LienTelegram | None = None
    est_ouverte: bool | None = None
    archivee: bool | None = None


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
    jours_parrainage: int
    examens: int = 0
    questions: int = 0
    extraits: int = 0


class PromotionEquipe(PromotionVue):
    description: str
    prix_fcfa: int | None
    duree_jours: int | None
    comment_payer: str
    jours_parrainage: int
    abonnement_id: UUID | None
    archivee_le: datetime | None
    code: str
    lien_telegram: str
    est_ouverte: bool
    en_attente: int = 0
    acceptes: int = 0
    declarations: int = 0  # paiements déclarés, à vérifier


class DemandeInscription(BaseModel):
    code: Annotated[str, _texte(4, 20)]
    pseudonyme: Annotated[str, _texte(2, 40)]
    accepte_notice: bool


class DemandePack(BaseModel):
    pseudonyme: Annotated[str, _texte(2, 40)]
    accepte_notice: bool
    accepte_conditions: bool = False
    code_parrain: Annotated[str, _texte(0, 20)] = ""


MoyenDistance = Literal["orange_money", "moov_money", "wave", "virement"]


class SaisieDeclaration(BaseModel):
    moyen: MoyenDistance
    reference: Annotated[str, _texte(4, 80)]


class DeclarationVue(Vue):
    id: UUID
    moyen: str
    reference: str
    statut: str
    motif: str
    declaree_le: datetime


class DeclarationEquipe(DeclarationVue):
    inscription_id: UUID
    nom: str


class DecisionDeclaration(BaseModel):
    confirmee: bool
    motif: Annotated[str, _texte(0, 300)] = ""

    @model_validator(mode="after")
    def _expliquee(self) -> Self:
        if not self.confirmee and len(self.motif) < 3:
            raise ValueError("Dites à l'étudiant pourquoi")
        return self


class PreferencesInscription(BaseModel):
    relances: bool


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
    relances: bool
    archivee: bool  # une année terminée : on y révise encore
    code_parrain: str  # vide sans parrainage, ou avant le premier paiement
    jours_parrainage: int
    declaration: DeclarationVue | None = None  # la dernière


class InscriptionEquipe(Vue):
    id: UUID
    nom: str
    pseudonyme: str
    statut: str
    matricule: str | None
    cree_le: datetime
    expire_le: datetime | None
    ecole: str
    filiere: str


class DecisionInscription(BaseModel):
    statut: StatutInscription


class ListeClasse(BaseModel):
    """La liste donnée par l'école. Elle sert à comparer, puis s'oublie : rien n'est enregistré."""

    noms: list[Annotated[str, _texte(0, 200)]] = Field(max_length=1000)


class Rapprochement(BaseModel):
    inscription_id: UUID
    nom: str
    pseudonyme: str
    trouve: str  # le nom de la liste, vide si personne ne ressemble
    accord: Literal["exact", "proche", "absent"]


class ResultatRapprochement(BaseModel):
    demandes: list[Rapprochement]
    sans_demande: list[str]


class AcceptationGroupee(BaseModel):
    inscriptions: list[UUID] = Field(min_length=1, max_length=1000)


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


class FactureVue(Vue):
    id: UUID
    numero: str
    emise_le: datetime
    places: int
    prix_par_etudiant_fcfa: int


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
    factures: list[FactureVue]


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


class QuestionSerie(QuestionSaisie):
    """Une question écrite par l'équipe : elle peut porter un thème, un cas, une image, un son."""

    theme: Annotated[str, _texte(0, 80)] = ""
    cas: Annotated[str, _texte(0, 2000)] = ""
    image_id: UUID | None = None
    image_description: Annotated[str, _texte(0, 300)] = ""
    audio_id: UUID | None = None
    audio_bambara_id: UUID | None = None
    fiche_id: UUID | None = None

    @model_validator(mode="after")
    def _image_decrite(self) -> Self:
        if self.image_id is None:
            self.image_description = ""
        elif len(self.image_description) < 3:
            raise ValueError("Décrivez l'image pour qui ne la voit pas")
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
    questions: list[QuestionSerie] = Field(default=[], max_length=100)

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
    theme: str
    cas: str
    image_id: UUID | None
    image_description: str
    audio_id: UUID | None
    audio_bambara_id: UUID | None
    fiche_id: UUID | None
    remarque: str
    retiree_le: datetime | None
    motif_retrait: str


class QuestionReserve(QuestionEquipe):
    """Une question déjà relue, à reprendre dans un nouvel exercice."""

    serie: str
    promotion: PromotionVue
    reponses: int
    reussite: int | None  # en pour cent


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


class RemarqueQuestion(BaseModel):
    question_id: UUID
    texte: Annotated[str, _texte(3, 500)]


class RemarquesSerie(BaseModel):
    remarques: list[RemarqueQuestion] = Field(min_length=1, max_length=100)


class RetraitQuestion(BaseModel):
    """Le motif est lu par les étudiants."""

    motif: Annotated[str, _texte(3, 300)]
    corriger: bool = False  # recopier la question dans un brouillon, à corriger puis à relire


class Retrait(BaseModel):
    serie: SerieEquipe
    brouillon: SerieEquipe | None
    notes_recalculees: int
    prevenus_par_telegram: int


class SerieEtudiant(SerieResume):
    nombre_questions: int
    etat: str  # a_venir | ouverte | commencee | terminee | fermee | verrouillee
    score: int | None = None  # pour un quiz, après la fermeture seulement
    meilleur_score: int | None = None


class QuestionPosee(BaseModel):
    """Ce que voit l'étudiant avant de répondre : jamais la bonne réponse."""

    id: UUID
    enonce: str
    choix: list[str]
    plusieurs: bool
    cas: str
    image_id: UUID | None
    image_description: str


class QuestionServie(QuestionPosee):
    rang: int
    secondes_restantes: float | None


class FicheLien(Vue):
    id: UUID
    titre: str


class CorrigeQuestion(BaseModel):
    question_id: UUID
    enonce: str
    choix: list[str]
    bonnes: list[int]
    explication: str
    cas: str
    image_id: UUID | None
    image_description: str
    audio_id: UUID | None
    audio_bambara_id: UUID | None
    fiche: FicheLien | None


class Correction(CorrigeQuestion):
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


class QuestionHorsLigne(CorrigeQuestion):
    image: str  # l'image elle-même (data:…) : il n'y aura pas de réseau pour la lire


class PaquetHorsLigne(BaseModel):
    """Un exercice entier avec ses corrections, gardé sur le téléphone."""

    serie: SerieResume
    promotion_id: UUID
    questions: list[QuestionHorsLigne]


class EnvoiHorsLigne(BaseModel):
    envoi_id: UUID  # tiré par le téléphone : un second envoi ne compte pas deux fois
    reponses: list[EnvoiReponse] = Field(min_length=1, max_length=100)


class QuestionExamen(QuestionPosee):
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


class EtatRevision(BaseModel):
    a_revoir: int  # dues maintenant
    nouvelles: int  # jamais vues en révision
    acquises: int  # justes au moins trois fois de suite
    total: int
    prochaine_le: datetime | None  # quand il n'y a plus rien à faire
    question: QuestionPosee | None


class CorrectionRevision(BaseModel):
    correction: Correction
    revoir_le: datetime


class QuestionRetiree(Vue):
    enonce: str
    motif_retrait: str


class Resultat(BaseModel):
    serie: SerieResume
    total: int
    score: int
    corrections: list[Correction]
    retirees: list[QuestionRetiree]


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
    mois: str  # « 2027-01 », vide pour toute l'année
    mois_disponibles: list[str]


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


class NoteOrateur(BaseModel):
    inscription_id: UUID
    note: int | None = Field(ge=0, le=20)
    appreciation: Annotated[str, _texte(0, 1000)] = ""


class NoteExpose(BaseModel):
    """La note de l'exposé, et s'il le faut une note à part pour certains orateurs."""

    note: int | None = Field(ge=0, le=20)
    appreciation: Annotated[str, _texte(0, 1000)] = ""
    orateurs: list[NoteOrateur] = Field(default=[], max_length=10)


class OrateurVue(BaseModel):
    inscription_id: UUID
    pseudonyme: str
    nom: str = ""  # rempli, comme sa note, pour la gestion seulement
    note: int | None = None
    appreciation: str = ""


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
    staffs_suivis: int = 0
    staffs_total: int = 0
    moyenne_staffs: float | None = None  # sur 20, exercices des staffs suivis


class ProgressionEtudiant(Progression):
    matricule: str
    nom: str
    pseudonyme: str


class SaisieFiche(BaseModel):
    titre: Annotated[str, _texte(3, 160)]
    contenu: Annotated[str, _texte(20, 6000)]


class RemarqueFiche(BaseModel):
    texte: Annotated[str, _texte(3, 500)]


class FicheResume(Vue):
    id: UUID
    titre: str


class FicheEtudiant(FicheResume):
    promotion_id: UUID
    contenu: str
    relue_par: str


class FicheEquipe(FicheEtudiant):
    statut: str
    remarque: str
    relue_le: datetime | None


class MediaVue(Vue):
    id: UUID
    type_mime: str


class ReglagesPublics(Vue):
    responsable: str = ""
    contact: str = ""
    conservation: str = ""
    conditions_vente: str = ""


class SaisieReglages(BaseModel):
    responsable: Annotated[str, _texte(0, 500)] = ""
    contact: Annotated[str, _texte(0, 500)] = ""
    conservation: Annotated[str, _texte(0, 1500)] = ""
    conditions_vente: Annotated[str, _texte(0, 4000)] = ""
    emetteur: Annotated[str, _texte(0, 800)] = ""


class EtatBot(BaseModel):
    """Ce qui empêche les messages de partir, dit en clair."""

    regle: bool
    joignable: bool
    nom: str
    rappels_passes_le: datetime | None
    rappels_en_marche: bool


class ReglagesEquipe(ReglagesPublics):
    emetteur: str = ""
    bot: EtatBot


class EssaiBot(BaseModel):
    recu: bool
    message: str


class SuiviPromotion(BaseModel):
    promotion: PromotionVue
    acceptes: int
    actifs: int  # ont répondu dans les sept derniers jours
    # Des étudiants dont la troisième semaine est finie, combien ont travaillé cette semaine-là.
    troisieme_semaine: int
    concernes: int


class QuestionDifficile(BaseModel):
    question_id: UUID
    enonce: str
    serie: str
    promotion_id: UUID
    reponses: int
    reussite: int  # en pour cent


class TableauDeBord(BaseModel):
    promotions: list[SuiviPromotion]
    questions_difficiles: list[QuestionDifficile]
    demandes: int
    declarations: int
    a_relire: int


class NouveauMembre(BaseModel):
    telephone: Annotated[str, _texte(6, 30)]
    role: RoleMembre


class MembreVue(Vue):
    id: UUID
    nom: str
    telephone: str
    role: str
    cree_le: datetime


# --- Staffs ---------------------------------------------------------------------------------

Support = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^(https://\S+)?$")
]


class QuestionStaff(QuestionSaisie):
    """Une question posée dans le groupe : on y répond d'un bouton, donc une seule bonne réponse."""

    choix: list[Choix] = Field(min_length=2, max_length=5)
    bonnes: list[int] = Field(min_length=1, max_length=1)


QuestionsStaff = Annotated[list[QuestionStaff], Field(max_length=5)]


class SaisieCandidature(BaseModel):
    genre: GenreStaff = GenreStaff.EXPOSE
    sujet: Annotated[str, _texte(5, 160)]
    plan: list[Annotated[str, _texte(3, 200)]] = Field(default=[], max_length=3)
    motivation: Annotated[str, _texte(0, 600)] = ""
    disponibilites: Annotated[str, _texte(3, 300)]
    avec: list[Annotated[str, _texte(5, 20)]] = Field(default=[], max_length=2)  # matricules
    questions: QuestionsStaff = []

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if self.genre == GenreStaff.EXPOSE:
            if len(self.plan) != 3:
                raise ValueError("Donnez les trois points de votre plan")
        else:
            self.plan = []
            if len(self.motivation) < 10:
                raise ValueError("Dites pourquoi vous proposez cet exercice")
            if len(self.questions) < 3:
                raise ValueError("Un exercice a de 3 à 5 questions")
        return self


class SaisiePreparation(BaseModel):
    support: Support = ""
    questions: QuestionsStaff

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if self.questions and len(self.questions) < 3:
            raise ValueError("Un exercice a de 3 à 5 questions")
        return self


class DecisionStaff(BaseModel):
    statut: StatutStaff
    motif: Annotated[str, _texte(0, 500)] = ""
    prevu_le: AwareDatetime | None = None

    @model_validator(mode="after")
    def _coherente(self) -> Self:
        if self.statut == StatutStaff.RETENU:
            if self.prevu_le is None:
                raise ValueError("Choisissez la date et l'heure du staff")
        elif self.statut in (StatutStaff.A_CORRIGER, StatutStaff.REFUSE):
            if len(self.motif) < 3:
                raise ValueError("Expliquez votre décision à l'étudiant")
        else:
            raise ValueError("Retenez, demandez une correction ou refusez")
        return self


class DateStaff(BaseModel):
    prevu_le: AwareDatetime


class AnnulationStaff(BaseModel):
    motif: Annotated[str, _texte(3, 500)]


class RelectureStaff(BaseModel):
    valide: bool
    motif: Annotated[str, _texte(0, 500)] = ""

    @model_validator(mode="after")
    def _expliquee(self) -> Self:
        if not self.valide and len(self.motif) < 3:
            raise ValueError("Dites ce qu'il faut corriger")
        return self


class GesteStaff(BaseModel):
    geste: Literal["suivant", "prolonger", "arreter"]


class ExposantVue(BaseModel):
    nom: str
    ecole: str
    filiere: str
    a_confirme: bool


class StaffVue(BaseModel):
    """Au programme : ce que tout le groupe voit."""

    id: UUID
    genre: str
    sujet: str
    plan: list[str]
    motivation: str
    prevu_le: datetime | None
    support: str
    statut: str
    etape: str
    exposants: list[ExposantVue]
    serie_id: UUID | None  # l'exercice à refaire, après la séance


class StaffExposant(StaffVue):
    """Pour qui le présente : la préparation et, après, l'avis reçu."""

    est_auteur: bool
    disponibilites: str
    motif: str
    questions: list[QuestionStaff]
    statut_questions: str
    motif_questions: str
    j_ai_confirme: bool
    note: int | None
    appreciation: str


class MesStaffs(BaseModel):
    promotion: PromotionVue
    lien_telegram: str
    telegram_relie: bool  # le groupe est tenu par le bot
    programme: list[StaffVue]
    les_miens: list[StaffExposant]


class ResultatStaff(BaseModel):
    pseudonyme: str
    nom: str
    bonnes: int


class StaffEquipe(StaffVue):
    disponibilites: str
    motif: str
    questions: list[QuestionStaff]
    statut_questions: str
    motif_questions: str
    relue_par: str
    fin_etape_le: datetime | None
    rang: int
    expose_id: UUID | None
    note: int | None
    appreciation: str
    orateurs: list[OrateurVue]
    presents: int
    resultats: list[ResultatStaff]


class NouveauGroupeStaffs(BaseModel):
    annee: int = Field(ge=1, le=3)


class GroupeVue(Vue):
    id: UUID
    titre: str
    relie_le: datetime
    promotion_id: UUID | None


class EtatGroupeVue(BaseModel):
    joignable: bool
    administrateur: bool = False
    manquants: list[str] = []
    membres: int | None = None


class CommunauteEquipe(BaseModel):
    telegram_regle: bool
    lien_invitation: str = ""  # à publier où le bot n'est pas : un canal, une école
    promotions: list[PromotionEquipe]
    groupes: list[GroupeVue]


class DemandeLiaisonGroupe(BaseModel):
    promotion_id: UUID | None = None  # vide : l'entrée de la communauté


class LiaisonGroupe(BaseModel):
    lien: str
    commande: str
    minutes: int


class OuvertureStaffs(BaseModel):
    """Un groupe de staffs ouvert à tous, visible sans compte."""

    promotion: PromotionVue
    prochains: list[StaffVue]


class DemandeStaffs(BaseModel):
    ecole: Annotated[str, _texte(2, 160)]
    filiere: Annotated[str, _texte(2, 120)]
    pseudonyme: Annotated[str, _texte(2, 40)]
    accepte_notice: bool


class EvenementTelegram(BaseModel):
    """Ce que Comptes transmet d'un groupe (voir comptes.groupes)."""

    type: Literal["relier", "entree", "bouton"]
    groupe_id: UUID | None = None
    compte_id: UUID | None = None
    titre: Annotated[str, _texte(0, 160)] = ""
    code: Annotated[str, _texte(0, 64)] = ""
    donnee: Annotated[str, _texte(0, 60)] = ""


class ReponseTelegram(BaseModel):
    accepter: bool = False
    texte: str = ""
    texte_groupe: str = ""
    alerte: bool = False
