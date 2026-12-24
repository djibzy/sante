import type { Comptage, Cumul } from '~/types/campagnes'

export const PETIT = 'moins de 5'

/** Un comptage tel qu'il s'affiche : « 45 », « moins de 5 », ou un tiret quand rien n'est mesuré. */
export function lireComptage(valeur: Comptage | undefined): string {
  if (valeur === null || valeur === undefined) return '–'
  return typeof valeur === 'number' ? nombre(valeur) : valeur
}

/** « 12500 » : « 12 500 ». */
export function nombre(valeur: number): string {
  return new Intl.NumberFormat('fr-FR').format(valeur).replace(/[  ]/g, ' ')
}

/**
 * Une somme telle qu'elle peut se dire : exacte, ou « au moins N » quand une part est
 * « moins de 5 » ou n'a pas été mesurée. Jamais un total inventé.
 */
export function lireCumul(cumul: Cumul): string {
  if (cumul.exact && cumul.valeur !== null) return nombre(cumul.valeur)
  if (cumul.parts === 0 || cumul.parts === cumul.non_mesures) return 'Non mesuré'
  if (cumul.minimum_connu > 0) return `au moins ${nombre(cumul.minimum_connu)}`
  return `moins de ${5 * Math.max(cumul.petits, 1)}`
}

/** La somme de plusieurs totaux, avec les mêmes réserves que chacun. */
export function sommeCumuls(cumuls: Cumul[]): Cumul {
  const somme = (cle: 'minimum_connu' | 'petits' | 'non_mesures' | 'parts') => cumuls.reduce((n, c) => n + c[cle], 0)
  const exact = cumuls.length > 0 && cumuls.every(c => c.exact)
  const total: Cumul = {
    valeur: exact ? cumuls.reduce((n, c) => n + (c.valeur ?? 0), 0) : null,
    minimum_connu: somme('minimum_connu'), petits: somme('petits'), non_mesures: somme('non_mesures'), parts: somme('parts'),
    exact, affichage: '',
  }
  return { ...total, affichage: lireCumul(total) }
}

/** Pourquoi le total n'est pas exact, en clair. */
export function reserveCumul(cumul: Cumul): string {
  if (cumul.exact || cumul.parts === 0) return ''
  const raisons: string[] = []
  // « moins de 5 » affiché tel quel se passe d'explication ; « au moins 200 » en demande une.
  if (cumul.petits && cumul.minimum_connu > 0) {
    raisons.push(`dont ${cumul.petits} « moins de 5 »`)
  }
  if (cumul.non_mesures && cumul.non_mesures < cumul.parts) {
    raisons.push(`${cumul.non_mesures} sans ce compteur`)
  }
  return raisons.join(', ')
}

/** Un poids de fichier lisible : « 340 Ko », « 2,4 Mo ». */
export function poids(octets: number): string {
  if (octets < 1024) return `${octets} octets`
  if (octets < 1024 * 1024) return `${Math.max(1, Math.round(octets / 1024))} Ko`
  // « 20 Mo », « 2,4 Mo » : pas de décimale inutile.
  return `${(octets / (1024 * 1024)).toFixed(1).replace(/\.0$/, '').replace('.', ',')} Mo`
}

/** Un montant en FCFA : « 150 000 FCFA » ; rien : « – ». */
export function fcfa(montant: number | null | undefined): string {
  return montant === null || montant === undefined ? '–' : `${nombre(montant)} FCFA`
}
