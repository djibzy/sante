export interface Choix { code: string, nom: string, nombre: number, voix: boolean }
export interface Referentiel {
  total: number
  /** Assez de centres dans chaque commune pour en parler partout. */
  ouvert: boolean
  nuit: number
  /** La fête du jour, si c'est un jour férié. */
  ferie: string | null
  types: Choix[]
  communes: Choix[]
  services: Choix[]
}
export interface Horaire { ouvre: string, ferme: string, pause_debut?: string, pause_fin?: string }

/** Ce que l'équipe écrit d'un centre. */
export interface Fiche {
  nom: string
  type: string
  commune: string
  quartier: string
  repere: string
  telephone: string
  telephone_2: string
  toujours_ouvert: boolean
  horaires: (Horaire | null)[]
  ferme_les_feries: boolean
  services: string[]
  latitude: number | null
  longitude: number | null
}
export type Mode = 'telephone' | 'sur_place'

export interface Centre extends Fiche {
  id: string
  ouvert_maintenant: boolean
  verifie_le: string
  verifie_mode: Mode
  a_confirmer: boolean
}
export interface PageCentres {
  elements: Centre[]
  total: number
  page: number
  par_page: number
  /** Ce que la recherche tapée demandait. */
  besoins: string[]
  commune: string | null
  nuit: boolean
}

export interface CentreEquipe extends Fiche {
  id: string
  statut: 'brouillon' | 'en_ligne' | 'retire'
  motif_retrait: string
  verifie_le: string | null
  verifie_mode: Mode | null
  a_confirmer: boolean
  essais: number
  dernier_essai_le: string | null
  signalements: string[]
}
export interface Bilan { en_ligne: number, a_verifier: number, verifies_recemment: number }
export interface Membre { id: string, nom: string, telephone: string, role: 'annuaire:admin' | 'annuaire:verificateur', numero_verifie: boolean | null }
export interface Changement { champ: string, avant: unknown, apres: unknown }
export interface Etape { le: string, action: string, par: string, mode: Mode | null, motif: string, signalements: string[], changements: Changement[] }
export interface LigneImport { numero: number, nom: string, commune: string, etat: 'ajout' | 'deja' | 'erreur', erreurs: string[], a_completer: string[] }
export interface ResultatImport { enregistre: boolean, lignes: LigneImport[] }
export interface Ferie { id: string | null, jour: string, nom: string }
export interface Compte { cle: string, nom: string, nombre: number }
export interface Frequentation { jours: number, pages: Compte[], portes: Compte[], besoins: (Compte & { commune: string, sans_reponse: number })[] }
