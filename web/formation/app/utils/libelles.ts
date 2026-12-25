import type { EtapeStaff, Moyen, Orateur, Promotion, StatutStaff } from '~/types/formation'

export const ANNEES = ['', '1re année', '2e année', '3e année']

/** « Soins infirmiers, 1re année, groupe A » ; un pack et les staffs portent leur titre. */
export function nomPromotion(p: Promotion): string {
  if (p.genre !== 'classe') return p.titre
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

const NOMS: Record<string, string> = { exercice: 'Exercice', quiz: 'Quiz', examen: 'Examen blanc' }

/** « Quiz », « Exercice », « Examen blanc » ou « Grand exercice du mois ». */
export const nomSerie = (s: { type: string, est_mensuelle: boolean }) =>
  s.est_mensuelle ? 'Grand exercice du mois' : NOMS[s.type]!

/** 13.5 devient « 13,5 sur 20 ». */
export const surVingt = (note: number | null) => (note === null ? '–' : `${String(note).replace('.', ',')} sur 20`)

/** 1 devient « 1 question », 3 « 3 questions ». */
export const compter = (n: number, mot: string) => `${n} ${mot.split(' ').map(m => (n > 1 ? `${m}s` : m)).join(' ')}`

export const MOYENS: Record<Moyen, string> = {
  orange_money: 'Orange Money', moov_money: 'Moov Money', wave: 'Wave', especes: 'Espèces', virement: 'Virement', offert: 'Offert',
}

/** Un temps qui reste : 3725 s devient « 1:02:05 », 65 s « 1:05 ». */
export function formaterCompte(secondes: number): string {
  const [h, m, s] = [Math.floor(secondes / 3600), Math.floor(secondes / 60) % 60, secondes % 60]
  const deux = (n: number) => String(n).padStart(2, '0')
  return h ? `${h}:${deux(m)}:${deux(s)}` : `${m}:${deux(s)}`
}

export const STATUTS_STAFF: Record<StatutStaff, string> = {
  propose: 'En attente de réponse', a_corriger: 'À corriger', retenu: 'Retenu', refuse: 'Non retenu', annule: 'Annulé', termine: 'Terminé',
}

export const ETAPES_STAFF: Record<EtapeStaff, string> = {
  attente: 'Pas encore commencé', annonce: 'Annoncé, on attend l\'heure', expose: 'Exposé en cours', questions: 'Questions du groupe',
  exercice: 'Exercice', correction: 'Correction', arret: 'Arrêt demandé', finie: 'Terminé',
}

/** « 2027-01 » devient « janvier 2027 ». */
export const nomMois = (mois: string) =>
  new Intl.DateTimeFormat('fr-FR', { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${mois}-01T00:00:00Z`))

/** La note d'un exposé telle qu'elle part : un champ vidé vaut « pas de note ». */
export const corpsNote = (n: { note: number | '' | null, appreciation: string, orateurs: Orateur[] }) => {
  const nombre = (v: number | '' | null) => (v === '' ? null : v)
  return {
    note: nombre(n.note), appreciation: n.appreciation,
    orateurs: n.orateurs.length > 1
      ? n.orateurs.map(o => ({ inscription_id: o.inscription_id, note: nombre(o.note), appreciation: o.appreciation }))
      : [],
  }
}
