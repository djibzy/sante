export interface Choix { code: string, nom: string, nombre: number }
export interface Referentiel { total: number, types: Choix[], communes: Choix[], services: Choix[] }
export interface Horaire { ouvre: string, ferme: string }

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
export interface PageCentres { elements: Centre[], total: number, page: number, par_page: number }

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
export interface Membre { id: string, nom: string, telephone: string, role: 'annuaire:admin' | 'annuaire:verificateur' }
