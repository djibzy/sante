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
  disponible_le: string | null
  disponible_contact: string
}

/** Un nouveau diplôme envoyé par une personne déjà vérifiée. */
export interface Changement {
  nom: string
  metier: string
  specialite: string
  numero_ordre: string
  statut: 'en_attente' | 'refuse'
  motif: string
  demande_le: string
}

export interface CartePro {
  identifiant: string
  nom: string
  metier: string
  specialite: string
  lien: string
  qr: string
}

export interface MonEspace {
  profil: Profil | null
  changement: Changement | null
  depots_ouverts: boolean
  lien_telegram: string
}

export interface Notice {
  responsable: string
  contact: string
  depots_ouverts: boolean
  photos_jours: number
  refus_jours: number
  disponible_jours: number
  inscrits_jours: number
  employeurs_ouverts: boolean
  offres_en_cours: number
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
  inscription_ici: boolean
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
  inscription_ici: boolean
  mise_en_avant: boolean
}

export interface Inscrit {
  nom: string
  telephone: string
  precision: string
  cree_le: string
}

export interface Annonce extends SaisieAnnonce {
  id: string
  statut: 'proposee' | 'publiee' | 'refusee' | 'retiree' | 'pourvue'
  motif: string
  publiee_le: string | null
  mise_en_avant_jusqu_au: string | null
  gardee: boolean
  inscrits: number
}

export interface AnnonceEquipe extends Annonce {
  auteur: string
  employeur: boolean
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

export interface Discussion extends Message {
  sujet: string
  salon: string
  dernier_id: string
  reponses: Message[]
}

/** Un message de groupe : un numéro propre à la discussion, jamais un nom. */
export interface MessageGroupe {
  id: string
  rang: number
  equipe: boolean
  metier: string
  texte: string
  retire: boolean
  masque: boolean
  le_mien: boolean
  cree_le: string
}
export interface DiscussionGroupe extends MessageGroupe {
  sujet: string
  dernier_id: string
  reponses: MessageGroupe[]
}
export interface SignaleGroupe extends MessageGroupe {
  groupe: string
  motifs: string[]
}
export interface Groupe {
  id: string
  nom: string
  description: string
  statut: 'propose' | 'ouvert' | 'ferme' | 'refuse'
  discussions: number
}
export interface MesGroupes {
  groupes: Groupe[]
  membres: number
  exclu: boolean
  exclu_jusqu_au: string | null
  exclu_motif: string
  metier_montrable: boolean
  mois_gardes: number
}
export interface Exclusion {
  id: string
  motif: string
  jusqu_au: string | null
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
  changement: boolean
}

export interface Demande extends DemandeResume {
  specialite: string
  service: string
  numero_ordre: string
  motif: string
  decide_le: string | null
  photos: string[]
  photos_ouvertes: boolean
  nouveau: Changement | null
  antecedents: { statut: Statut, le: string }[]
}

export interface Reglages {
  depots_ouverts: boolean
  lien_telegram: string
  responsable: string
  contact: string
  employeurs_ouverts: boolean
  regle_verification: string
}

export interface Attente {
  diplomes: number
  signales: number
  groupes: number
  annonces: number
}

interface Compte {
  cle: string
  nombre: number
}
interface ChiffresAnnonces {
  publiees: number
  en_ligne: number
  pourvues: number
}
export interface Chiffres {
  membres: number
  nouveaux_30_jours: number
  en_attente: number
  disponibles: number
  par_metier: Compte[]
  par_ville: Compte[]
  emplois: ChiffresAnnonces
  formations: ChiffresAnnonces
}

export interface Disponible {
  nom: string
  metier: string
  specialite: string
  ville: string
  identifiant: string | null
  disponible_contact: string
  disponible_le: string
}

export interface LigneJournal {
  id: string
  le: string
  action: string
  acteur: string
  concerne: string
  precision: string
}

export interface Membre {
  id: string
  nom: string
  telephone: string
  role: 'professionnels:admin' | 'professionnels:moderateur'
  cree_le: string
}
