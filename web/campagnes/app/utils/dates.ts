/** Dates et heures à l'heure de Bamako, qui est l'heure UTC toute l'année. */
const JOURS = ['dimanche', 'lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi']
const MOIS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']

export function aujourdHui(): string {
  return new Date().toISOString().slice(0, 10)
}

/** « 2026-12-01 » : « mardi 1 déc. ». */
export function jourLong(jour: string | null | undefined): string {
  if (!jour) return 'Date à fixer'
  const date = new Date(`${jour.slice(0, 10)}T12:00:00Z`)
  return `${JOURS[date.getUTCDay()]} ${date.getUTCDate()} ${MOIS[date.getUTCMonth()]}`
}

/** « 08:30:00 » : « 8 h 30 ». */
export function heureCourte(heure: string | null | undefined): string {
  if (!heure) return ''
  const [h, m] = heure.split(':')
  return `${Number(h)} h${m === '00' ? '' : ` ${m}`}`
}

/** « de 8 h 30 à 11 h 30 », ou rien. */
export function creneau(debut: string | null | undefined, fin: string | null | undefined): string {
  return debut && fin ? `de ${heureCourte(debut)} à ${heureCourte(fin)}` : ''
}

/** « 2026-12-01 » – « 2026-12-31 » : « du 1 déc. au 31 déc. 2026 ». */
export function periode(debut: string | null | undefined, fin: string | null | undefined): string {
  if (!debut || !fin) return 'Dates à fixer'
  const court = (jour: string) => `${Number(jour.slice(8, 10))} ${MOIS[Number(jour.slice(5, 7)) - 1]}`
  return `du ${court(debut)} au ${court(fin)} ${fin.slice(0, 4)}`
}

/** Pour un champ « heure » : « 08:30:00 » devient « 08:30 ». */
export function pourChampHeure(heure: string | null | undefined): string {
  return heure ? heure.slice(0, 5) : ''
}

/** Maintenant, pour un champ date-heure (heure de Bamako) : « 2026-12-01T10:05 ». */
export function maintenantLocal(): string {
  return new Date().toISOString().slice(0, 16)
}

/** Instant ISO de l'API vers un champ date-heure. */
export function pourChampInstant(iso: string | null | undefined): string {
  return iso ? new Date(iso).toISOString().slice(0, 16) : ''
}

/** Champ date-heure (heure de Bamako) vers l'instant envoyé à l'API. */
export function instant(valeur: string): string {
  return `${valeur.slice(0, 16)}:00Z`
}

/** Instant ISO de l'API, avec l'année et la seconde : « 2 déc. 2026, 14:05:09 » (journal). */
export function instantPrecis(iso: string): string {
  const d = new Date(iso)
  const deux = (n: number) => String(n).padStart(2, '0')
  return `${d.getUTCDate()} ${MOIS[d.getUTCMonth()]} ${d.getUTCFullYear()}, ${deux(d.getUTCHours())}:${deux(d.getUTCMinutes())}:${deux(d.getUTCSeconds())}`
}
