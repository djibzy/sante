/** Couleurs et tracés des tenues dessinées de l'accueil (cadre de 100 × 125, vues de face). */
export type Forme = 'tunique' | 'blouse'

export const CONTOURS: Record<Forme, string> = {
  tunique: 'M40 17L27 21L11 43L22 52L29 45L28 104Q50 108 72 104L71 45L78 52L89 43L73 21L60 17L50 35Z',
  blouse: 'M41 14L26 19L13 70L24 73L31 38L27 117L73 117L69 38L76 73L87 70L74 19L59 14L50 24Z',
}

/** Mélange de deux couleurs « #rrggbb » ; part : 0 la première, 1 la seconde. */
export function meler(a: string, b: string, part: number) {
  const canal = (h: string, i: number) => Number.parseInt(h.slice(i, i + 2), 16)
  return `#${[1, 3, 5].map(i => Math.round(canal(a, i) + (canal(b, i) - canal(a, i)) * part).toString(16).padStart(2, '0')).join('')}`
}

export function teintes(hex: string) {
  if (hex === '#ffffff') return { base: hex, ombre: '#dcd9ea', trait: '#a3a0bd', clair: '#ffffff', col: '#c9cde0', fil: '#1000d0' }
  const encre = '#0b0a1f'
  return { base: hex, ombre: meler(hex, encre, 0.2), trait: meler(hex, encre, 0.42), clair: meler(hex, '#ffffff', 0.22), col: meler(hex, encre, 0.4), fil: '#ffffff' }
}
