/** Réponses de l'API Formation (voir services/formation/src/formation/schemas.py). */
export interface Promotion {
  id: string
  ecole: string
  filiere: string
  annee: number
  classe: string
  genre: 'classe' | 'pack' | 'communaute'
  titre: string // vide pour une classe
}

/** Un pack en vente, visible sans compte. */
export interface Pack {
  id: string
  titre: string
  filiere: string
  annee: number
  description: string
  prix_fcfa: number
  duree_jours: number
  jours_parrainage: number
  examens: number
  questions: number
  extraits: number
}

export interface PromotionEquipe extends Promotion {
  code: string
  lien_telegram: string
  est_ouverte: boolean
  en_attente: number
  acceptes: number
  description: string
  prix_fcfa: number | null
  duree_jours: number | null
  comment_payer: string
  jours_parrainage: number
  abonnement_id: string | null
  archivee_le: string | null
  declarations: number
}

export interface Inscription {
  id: string
  statut: 'en_attente' | 'acceptee' | 'refusee'
  matricule: string | null
  pseudonyme: string
  promotion: Promotion
  lien_telegram: string
  acces: 'ouvert' | 'ferme' | 'expire' | 'en_pause'
  expire_le: string | null
  prix_fcfa: number | null
  comment_payer: string
  relances: boolean
  archivee: boolean // une année terminée : on y révise encore
  code_parrain: string // vide sans parrainage, ou avant le premier paiement
  jours_parrainage: number
  declaration: Declaration | null // la dernière
}

export type MoyenDistance = 'orange_money' | 'moov_money' | 'wave' | 'virement'

/** « J'ai payé » : ce que l'étudiant déclare, avant que l'équipe ne le vérifie. */
export interface Declaration {
  id: string
  moyen: MoyenDistance
  reference: string
  statut: 'en_attente' | 'confirmee' | 'refusee'
  motif: string
  declaree_le: string
}

export interface DeclarationEquipe extends Declaration {
  inscription_id: string
  nom: string
}

/** La liste de l'école, comparée aux demandes. */
export interface Rapprochement {
  demandes: { inscription_id: string, nom: string, pseudonyme: string, trouve: string, accord: 'exact' | 'proche' | 'absent' }[]
  sans_demande: string[]
}

export interface InscriptionEquipe {
  id: string
  nom: string
  pseudonyme: string
  statut: Inscription['statut']
  matricule: string | null
  cree_le: string
  expire_le: string | null
  ecole: string // dites par l'étudiant, pour les staffs ; vides ailleurs
  filiere: string
}

export type Moyen = 'orange_money' | 'moov_money' | 'wave' | 'especes' | 'virement' | 'offert'

export interface SaisiePaiement {
  montant_fcfa: number
  moyen: Moyen
  reference: string
}

export interface Paiement extends SaisiePaiement {
  id: string
  inscription_id: string | null
  jours: number
  enregistre_le: string
  annule_le: string | null
}

export interface Abonnement {
  id: string
  ecole: string
  places: number
  places_prises: number
  prix_par_etudiant_fcfa: number
  fin: string
  en_cours: boolean
  note: string
  code_responsable: string | null
  attendu_fcfa: number
  recu_fcfa: number
  promotions: Promotion[]
  responsables: { id: string, nom: string, cree_le: string }[]
  paiements: Paiement[]
  factures: { id: string, numero: string, emise_le: string, places: number, prix_par_etudiant_fcfa: number }[]
}

/** Ce que voit la personne désignée par l'école. */
export interface Ecole {
  id: string
  ecole: string
  places: number
  places_prises: number
  fin: string
  en_cours: boolean
  promotions: (Promotion & { acceptes: number })[]
}

export type TypeSerie = 'exercice' | 'quiz' | 'examen'

export interface SerieResume {
  id: string
  type: TypeSerie
  titre: string
  consigne: string
  ouvre_le: string
  ferme_le: string | null
  secondes_par_question: number | null
  duree_minutes: number | null
  est_mensuelle: boolean
  est_libre: boolean
}

export interface SerieEtudiant extends SerieResume {
  nombre_questions: number
  etat: 'a_venir' | 'ouverte' | 'commencee' | 'terminee' | 'fermee' | 'verrouillee'
  score: number | null
  meilleur_score: number | null
}

export interface QuestionSaisie {
  enonce: string
  choix: string[]
  bonnes: number[]
  explication: string
}

/** Ce qui se lit avec l'énoncé : le cas pratique, l'image. */
export interface ContexteQuestion {
  cas: string
  image_id: string | null
  image_description: string
}

/** Une question écrite par l'équipe : un étudiant et un exposant n'écrivent que QuestionSaisie. */
export interface QuestionSerie extends QuestionSaisie, ContexteQuestion {
  theme: string
  audio_id: string | null
  audio_bambara_id: string | null
  fiche_id: string | null
}

export interface QuestionEquipe extends QuestionSerie {
  id: string
  remarque: string
  retiree_le: string | null
  motif_retrait: string
}

/** Une question déjà relue, à reprendre. */
export interface QuestionReserve extends QuestionEquipe {
  serie: string
  promotion: Promotion
  reponses: number
  reussite: number | null
}

export interface SerieEquipe extends SerieResume {
  promotion_id: string
  statut: 'brouillon' | 'relue' | 'publiee'
  relue_par: string
  relue_le: string | null
  questions: QuestionEquipe[]
}

export interface Retrait {
  serie: SerieEquipe
  brouillon: SerieEquipe | null
  notes_recalculees: number
  prevenus_par_telegram: number
}

export interface QuestionCorrigee extends QuestionSaisie, ContexteQuestion {
  question_id: string
  audio_id: string | null
  audio_bambara_id: string | null
  fiche: FicheResume | null
}

export interface Correction extends QuestionCorrigee {
  votre_choix: number[]
  correcte: boolean
  hors_delai: boolean
}

export interface QuestionPosee extends ContexteQuestion {
  id: string
  enonce: string
  choix: string[]
  plusieurs: boolean
}

/** Un exercice entier, gardé sur le téléphone avec ses corrections. */
export interface PaquetHorsLigne {
  serie: SerieResume
  promotion_id: string
  questions: (QuestionCorrigee & { image: string })[]
}

export interface Avancement {
  serie: SerieResume
  total: number
  faites: number
  question: (QuestionPosee & { rang: number, secondes_restantes: number | null }) | null
  terminee: boolean
  score: number | null
  correction: Correction | null
}

export interface CopieExamen {
  serie: SerieResume
  total: number
  questions: (QuestionPosee & { choisis: number[] })[]
  secondes_restantes: number
  terminee: boolean
  score: number | null
  se_refait: boolean
}

export interface EtatRevision {
  a_revoir: number
  nouvelles: number
  acquises: number
  total: number
  prochaine_le: string | null
  question: QuestionPosee | null
}

export interface Resultat {
  serie: SerieResume
  total: number
  score: number
  corrections: Correction[]
  retirees: { enonce: string, motif_retrait: string }[]
}

export interface Classement {
  quiz_comptes: number
  lignes: { rang: number, pseudonyme: string, points: number, quiz_faits: number, duree_ms: number, vous: boolean }[]
  mois: string // « 2027-01 », vide pour toute l'année
  mois_disponibles: string[]
}

export interface Orateur {
  inscription_id: string
  pseudonyme: string
  nom: string
  note: number | null // pour la gestion seulement
  appreciation: string
}

export interface Expose {
  id: string
  titre: string
  consigne: string
  lieu: string
  prevu_le: string
  support: string
  orateurs: Orateur[]
  est_orateur: boolean
  note: number | null
  appreciation: string
}

export interface Proposition extends QuestionSaisie {
  id: string
  statut: 'en_attente' | 'retenue' | 'refusee'
  motif: string
  cree_le: string
}

export interface PropositionEquipe extends Proposition {
  pseudonyme: string
}

export interface Progression {
  exercices_faits: number
  exercices_total: number
  quiz_faits: number
  quiz_total: number
  moyenne_quiz: number | null
  examens_faits: number
  examens_total: number
  moyenne_examens: number | null
  exposes_faits: number
  moyenne_exposes: number | null
  questions_retenues: number
  staffs_suivis: number
  staffs_total: number
  moyenne_staffs: number | null
}

export interface ProgressionEtudiant extends Progression {
  matricule: string
  nom: string
  pseudonyme: string
}

export interface Membre {
  id: string
  nom: string
  telephone: string
  role: 'formation:admin' | 'formation:relecteur'
  cree_le: string
}

export type GenreStaff = 'expose' | 'exercice'
export type StatutStaff = 'propose' | 'a_corriger' | 'retenu' | 'refuse' | 'annule' | 'termine'
export type EtapeStaff = 'attente' | 'annonce' | 'expose' | 'questions' | 'exercice' | 'correction' | 'arret' | 'finie'

/** Au programme : ce que tout le groupe voit. */
export interface Staff {
  id: string
  genre: GenreStaff
  sujet: string
  plan: string[]
  motivation: string
  prevu_le: string | null
  support: string
  statut: StatutStaff
  etape: EtapeStaff
  exposants: { nom: string, ecole: string, filiere: string, a_confirme: boolean }[]
  serie_id: string | null
}

interface PreparationStaff {
  disponibilites: string
  motif: string
  questions: QuestionSaisie[]
  statut_questions: 'absentes' | 'a_relire' | 'a_corriger' | 'relues'
  motif_questions: string
  note: number | null
  appreciation: string
}

export interface StaffExposant extends Staff, PreparationStaff {
  est_auteur: boolean
  j_ai_confirme: boolean
}

export interface MesStaffs {
  promotion: Promotion
  lien_telegram: string
  telegram_relie: boolean
  programme: Staff[]
  les_miens: StaffExposant[]
}

export interface StaffEquipe extends Staff, PreparationStaff {
  orateurs: Orateur[]
  relue_par: string
  fin_etape_le: string | null
  rang: number
  expose_id: string | null
  presents: number
  resultats: { pseudonyme: string, nom: string, bonnes: number }[]
}

export interface OuvertureStaffs {
  promotion: Promotion
  prochains: Staff[]
}

export interface GroupeTelegram {
  id: string
  titre: string
  relie_le: string
  promotion_id: string | null // vide : l'entrée de la communauté
}

export interface CommunauteEquipe {
  telegram_regle: boolean
  lien_invitation: string
  promotions: PromotionEquipe[]
  groupes: GroupeTelegram[]
}

export interface FicheResume {
  id: string
  titre: string
}

export interface FicheCours extends FicheResume {
  promotion_id: string
  contenu: string
  relue_par: string
}

export interface FicheEquipe extends FicheCours {
  statut: 'brouillon' | 'relue' | 'publiee'
  remarque: string
  relue_le: string | null
}

/** Écrits par l'équipe, lus par tous : rien n'est inventé quand un texte manque. */
export interface ReglagesPublics {
  responsable: string
  contact: string
  conservation: string
  conditions_vente: string
}

export interface ReglagesEquipe extends ReglagesPublics {
  emetteur: string
  bot: { regle: boolean, joignable: boolean, nom: string, rappels_passes_le: string | null, rappels_en_marche: boolean }
}

export interface TableauDeBord {
  promotions: { promotion: Promotion, acceptes: number, actifs: number, troisieme_semaine: number, concernes: number }[]
  questions_difficiles: { question_id: string, enonce: string, serie: string, promotion_id: string, reponses: number, reussite: number }[]
  demandes: number
  declarations: number
  a_relire: number
}
