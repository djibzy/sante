/** Réponses de l'API Formation (voir services/formation/src/formation/schemas.py). */
export interface Promotion {
  id: string
  ecole: string
  filiere: string
  annee: number
  classe: string
}

export interface PromotionEquipe extends Promotion {
  code: string
  lien_telegram: string
  est_ouverte: boolean
  en_attente: number
  acceptes: number
}

export interface Inscription {
  id: string
  statut: 'en_attente' | 'acceptee' | 'refusee'
  matricule: string | null
  pseudonyme: string
  promotion: Promotion
  lien_telegram: string
}

export interface InscriptionEquipe {
  id: string
  nom: string
  pseudonyme: string
  statut: Inscription['statut']
  matricule: string | null
  cree_le: string
}

export type TypeSerie = 'exercice' | 'quiz'

export interface SerieResume {
  id: string
  type: TypeSerie
  titre: string
  consigne: string
  ouvre_le: string
  ferme_le: string | null
  secondes_par_question: number | null
  est_mensuelle: boolean
}

export interface SerieEtudiant extends SerieResume {
  nombre_questions: number
  etat: 'a_venir' | 'ouverte' | 'commencee' | 'terminee' | 'fermee'
  score: number | null
}

export interface QuestionSaisie {
  enonce: string
  choix: string[]
  bonnes: number[]
  explication: string
}

export interface SerieEquipe extends SerieResume {
  promotion_id: string
  statut: 'brouillon' | 'relue' | 'publiee'
  relue_par: string
  relue_le: string | null
  questions: (QuestionSaisie & { id: string })[]
}

export interface Correction {
  question_id: string
  enonce: string
  choix: string[]
  bonnes: number[]
  explication: string
  votre_choix: number[]
  correcte: boolean
  hors_delai: boolean
}

export interface Avancement {
  serie: SerieResume
  total: number
  faites: number
  question: {
    id: string
    rang: number
    enonce: string
    choix: string[]
    plusieurs: boolean
    secondes_restantes: number | null
  } | null
  terminee: boolean
  score: number | null
  correction: Correction | null
}

export interface Resultat {
  serie: SerieResume
  total: number
  score: number
  corrections: Correction[]
}

export interface Classement {
  quiz_comptes: number
  lignes: { rang: number, pseudonyme: string, points: number, quiz_faits: number, duree_ms: number, vous: boolean }[]
}

export interface Orateur {
  inscription_id: string
  pseudonyme: string
  nom: string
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
  exposes_faits: number
  moyenne_exposes: number | null
  questions_retenues: number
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
