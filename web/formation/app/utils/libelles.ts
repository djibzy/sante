import type { Promotion } from '~/types/formation'

const ANNEES = ['', '1re année', '2e année', '3e année']

/** « Soins infirmiers, 1re année, groupe A ». */
export function nomPromotion(p: Promotion): string {
  return [p.filiere, ANNEES[p.annee], p.classe].filter(Boolean).join(', ')
}

/** Heure de Bamako (UTC toute l'année) pour un champ « datetime-local », et retour. */
export const versChamp = (iso: string | null) => (iso ? new Date(iso).toISOString().slice(0, 16) : '')
export const depuisChamp = (valeur: string) => (valeur ? `${valeur}:00Z` : null)

/** 75 400 ms devient « 1 min 15 s ». */
export function formaterDuree(ms: number): string {
  const secondes = Math.round(ms / 1000)
  const minutes = Math.floor(secondes / 60)
  return minutes ? `${minutes} min ${secondes % 60} s` : `${secondes} s`
}

/** « Quiz », « Exercice » ou « Grand exercice du mois ». */
export const nomSerie = (s: { type: string, est_mensuelle: boolean }) =>
  s.est_mensuelle ? 'Grand exercice du mois' : s.type === 'quiz' ? 'Quiz' : 'Exercice'

/** 13.5 devient « 13,5 sur 20 ». */
export const surVingt = (note: number | null) => (note === null ? '–' : `${String(note).replace('.', ',')} sur 20`)
