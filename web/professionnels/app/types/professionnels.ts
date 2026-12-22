/** Réponses de l'API (voir services/professionnels/src/professionnels/schemas.py). */
export type Statut = 'en_attente' | 'valide' | 'refuse' | 'suspendu'
export type TypeAnnonce = 'emploi' | 'formation'

export interface Profil {
  identifiant: string | null
  nom: string
  metier: string
  specialite: string
  lieu_travail: string
  service: string
  ville: string
  numero_ordre: string
  statut: Statut
  motif: string
  demande_le: string
  alertes_emploi: boolean
  alertes_formation: boolean
}

export interface MonEspace {
  profil: Profil | null
  depots_ouverts: boolean
  lien_telegram: string
}

export interface Notice {
  responsable: string
  contact: string
  depots_ouverts: boolean
  photos_jours: number
  refus_jours: number
}

export interface SaisieAnnonce {
  type: TypeAnnonce
  titre: string
  structure: string
  lieu: string
  description: string
  contact: string
  contrat: string
  cout_fcfa: number | null
  debut_le: string | null
  date_limite: string | null
  metiers: string[]
  // Formation seulement.
  publique: boolean
  theme: string
  ville: string
  en_ligne: boolean
  fin_le: string | null
  lien: string
  inscriptions_ouvertes: boolean
}

export type EtatFormation = 'ouvert' | 'bientot' | 'clos' | 'en_cours' | 'termine'

/** Une formation du catalogue public. */
export interface Formation {
  id: string
  etat: EtatFormation
  titre: string
  structure: string
  theme: string
  ville: string
  en_ligne: boolean
  lieu: string
  description: string
  contact: string
  lien: string
  cout_fcfa: number | null
  debut_le: string | null
  fin_le: string | null
  date_limite: string | null
  metiers: string[]
}

export interface Annonce extends SaisieAnnonce {
  id: string
  statut: 'proposee' | 'publiee' | 'refusee' | 'retiree' | 'pourvue'
  motif: string
  publiee_le: string | null
}

export interface AnnonceEquipe extends Annonce {
  auteur: string
}

export interface Message {
  id: string
  auteur: string
  metier: string
  equipe: boolean
  texte: string
  retire: boolean
  le_mien: boolean
  signale: boolean
  cree_le: string
}

export interface DemandeResume {
  id: string
  nom: string
  metier: string
  ville: string
  lieu_travail: string
  statut: Statut
  identifiant: string | null
  demande_le: string
}

export interface Demande extends DemandeResume {
  specialite: string
  service: string
  numero_ordre: string
  motif: string
  decide_le: string | null
  photos: string[]
  antecedents: { statut: Statut, le: string }[]
}

export interface Reglages {
  depots_ouverts: boolean
  lien_telegram: string
  responsable: string
  contact: string
}

export interface LigneJournal {
  le: string
  action: string
  acteur: string
  concerne: string
}

export interface Membre {
  id: string
  nom: string
  telephone: string
  role: 'professionnels:admin' | 'professionnels:moderateur'
  cree_le: string
}
