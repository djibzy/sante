import type { Annonce, Statut } from '~/types/professionnels'

export const METIERS: Record<string, string> = {
  infirmier: 'Infirmier, infirmière',
  sage_femme: 'Sage-femme',
  medecin: 'Médecin',
  pharmacien: 'Pharmacien, pharmacienne',
  technicien: 'Technicien, technicienne de santé',
  aide_soignant: 'Aide-soignant, aide-soignante',
  autre: 'Autre métier de la santé',
}
export const nomMetier = (cle: string) => METIERS[cle] ?? cle

export const STATUTS: Record<Statut, string> = {
  en_attente: 'À vérifier',
  valide: 'Vérifié',
  refuse: 'Refusé',
  suspendu: 'Suspendu',
}
export const STATUTS_ANNONCE: Record<Annonce['statut'], string> = {
  proposee: 'Proposée',
  publiee: 'En ligne',
  refusee: 'Refusée',
  retiree: 'Retirée',
  pourvue: 'Pourvue',
}

/** « 0 » : gratuit ; vide : non précisé. */
export const nomCout = (cout: number | null) => (cout === null ? '' : cout === 0 ? 'Gratuit' : formaterFcfa(cout))
export const aujourdhui = () => new Date().toISOString().slice(0, 10)
/** Passée, une annonce ne se voit plus chez les professionnels. */
export const estPassee = (a: Annonce) => a.date_limite < aujourdhui()
