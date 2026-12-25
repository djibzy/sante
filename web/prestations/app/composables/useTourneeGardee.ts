import type { ContratResume, Offre, PartenaireResume, Tournee } from '~/types/prestations'

/** La tournée du jour, gardée sur le téléphone pour l'ouvrir sans réseau (effacée à la déconnexion). */
export const TOURNEE_GARDEE = 'prestations-tournee'

export interface TourneeGardee {
  personne: string
  quand: string
  tournee: Tournee
  offre: Offre
  partenaires: PartenaireResume[]
  contrats: ContratResume[]
}

export function lireTournee(personne: string | undefined, jour: string): TourneeGardee | null {
  const gardee = lireLocal<TourneeGardee>(TOURNEE_GARDEE)
  return gardee && gardee.personne === personne && gardee.tournee.jour === jour ? gardee : null
}
