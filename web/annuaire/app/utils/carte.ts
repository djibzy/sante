import type { Centre } from '~/types/annuaire'

export interface Lieu { latitude: number, longitude: number }

/** Ce que couvre public/carte ; la même emprise que `annuaire/referentiel.py`, qui a le dernier mot. */
export const EMPRISE = { sud: 12.48, ouest: -8.15, nord: 12.78, est: -7.83 }
export const dansBamako = ({ latitude, longitude }: Lieu) =>
  latitude >= EMPRISE.sud && latitude <= EMPRISE.nord && longitude >= EMPRISE.ouest && longitude <= EMPRISE.est

/** La place d'un centre, ou null si l'équipe ne l'a pas encore prise. */
export const lieuDe = (c: Pick<Centre, 'latitude' | 'longitude'>): Lieu | null =>
  c.latitude === null || c.longitude === null ? null : { latitude: c.latitude, longitude: c.longitude }

/**
 * L'adresse universelle de Google Maps : l'application s'ouvre si elle est installée, le site sinon.
 * Aucune clé, et seul le centre y figure : le départ, c'est Maps qui le demande à la personne.
 */
export function lienItineraire(c: Pick<Centre, 'latitude' | 'longitude'>): string {
  const lieu = lieuDe(c)
  return lieu ? `https://www.google.com/maps/dir/?api=1&destination=${lieu.latitude},${lieu.longitude}` : ''
}

const N = String.raw`(-?\d{1,3}\.\d+)`
const FORMES = [
  new RegExp(`!3d${N}!4d${N}`), // le repère d'un lieu Google Maps, plus juste que le centre de l'écran
  new RegExp(String.raw`[?&](?:q|query|ll|destination|daddr)=(?:loc:)?${N},\s*${N}`),
  new RegExp(`@${N},${N}`),
  new RegExp(String.raw`^(?:geo:)?\(?${N}\s*[,; ]\s*${N}\)?`),
]

/** Une position copiée de Google Maps : un lien complet, ou « 12.63920, -8.00290 ». */
export function lirePosition(texte: string): Lieu | string {
  let propre = texte.trim()
  if (/goo\.gl\//i.test(propre)) return 'Ce lien court ne dit pas la position. Dans Maps, appuyez longtemps sur le centre, puis copiez les deux nombres.'
  try {
    propre = decodeURIComponent(propre).replaceAll('+', ' ')
  } catch { /* un « % » seul : on lit le texte tel quel */ }
  for (const forme of FORMES) {
    const trouve = forme.exec(propre)
    if (!trouve) continue
    const lieu = { latitude: arrondir(Number(trouve[1])), longitude: arrondir(Number(trouve[2])) }
    return dansBamako(lieu) ? lieu : 'Cette position n\'est pas à Bamako.'
  }
  return 'Position illisible. Collez un lien Google Maps, ou deux nombres comme 12.6392, -8.0029.'
}

/** Cinq décimales : à un mètre près, bien assez pour une porte d'entrée. */
export const arrondir = (degres: number) => Number(degres.toFixed(5))
