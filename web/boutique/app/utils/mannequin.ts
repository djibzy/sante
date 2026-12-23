import type { Emplacement } from '~/utils/logos'

/**
 * Le mannequin photographié (« Composer ma tenue », fiches, idées de tenues) : une femme et un
 * homme, images générées par IA, découpées vêtement par vêtement (outils/mannequin.py). Chaque
 * vêtement est une photo blanche, teintée dans l'interface, dans un cadre de 1 × 2.
 */
export type Genre = 'femme' | 'homme'

/** Formes photographiées. Une forme absente d'ici reste dessinée (IllustrationArticle). */
export const PHOTOGRAPHIES = ['tunique', 'polo', 'pantalon', 'pantalon-cargo', 'blouse', 'gilet', 'basket', 'sabot', 'calot'] as const
export const estPhotographiee = (forme: string | null | undefined) => (PHOTOGRAPHIES as readonly string[]).includes(forme ?? '')

/** Ce que porte le mannequin pour présenter un seul article : une tenue de bloc a deux pièces. */
export function piecesDeLArticle(forme: string | null): Partial<Record<'haut' | 'bas' | 'dessus' | 'chaussures' | 'calot', string>> | null {
  if (forme === 'tenue-de-bloc') return { haut: 'tunique', bas: 'pantalon' }
  const piece = forme && estPhotographiee(forme) ? PIECE_DE_FORME[forme] : undefined
  return piece ? { [piece]: forme! } : null
}

/** Ce que la photo montre d'un article : la partie du corps qui le porte. */
export type Cadrage = 'pied' | 'buste' | 'broderie' | 'jambes' | 'pieds' | 'tete'
const CADRAGES: Record<string, Cadrage> = { haut: 'buste', dessus: 'buste', bas: 'jambes', chaussures: 'pieds', calot: 'tete' }
export function cadrageDeLArticle(forme: string | null): Cadrage {
  const cles = Object.keys(piecesDeLArticle(forme) ?? {})
  return cles.length === 1 ? CADRAGES[cles[0]!] ?? 'pied' : 'pied'
}

/**
 * Place de la broderie, en pour cent du cadre, centre du motif. Relevée sur les photos : le logo
 * tombe sur la poitrine côté cœur (à droite de l'image), le nom juste dessous, jamais sur une
 * couture ; il suit la pente de la manche.
 */
interface Repere { x: number, y: number, largeur: number, hauteur: number, angle?: number }
const POITRINE: Record<string, Repere> = {
  tunique: { x: 60, y: 24.8, largeur: 8.4, hauteur: 3.4 },
  polo: { x: 60.5, y: 25.6, largeur: 8.4, hauteur: 3.4 },
  blouse: { x: 62.6, y: 27, largeur: 8.4, hauteur: 3.4 },
  gilet: { x: 62.4, y: 26.4, largeur: 8.4, hauteur: 3.4 },
}
const MANCHE: Record<string, Repere> = {
  tunique: { x: 72.6, y: 28.4, largeur: 6, hauteur: 2.8, angle: -16 },
  polo: { x: 70.4, y: 26.4, largeur: 5.4, hauteur: 2.4, angle: -14 },
  blouse: { x: 71.4, y: 29.4, largeur: 5.4, hauteur: 2.8, angle: -10 },
  gilet: { x: 71.4, y: 29.4, largeur: 5.4, hauteur: 2.8, angle: -10 },
}
const DOS: Repere = { x: 50, y: 28, largeur: 21, hauteur: 8 }

export function repereLogo(forme: string, emplacement: Emplacement): Repere | null {
  if (emplacement === 'dos') return DOS
  return (emplacement === 'manche' ? MANCHE : POITRINE)[forme] ?? null
}
/** Le nom brodé : sous le logo s'il est sur la poitrine, à sa place sinon. */
export function repereNom(forme: string, avecLogo: boolean): Repere | null {
  const poitrine = POITRINE[forme]
  return poitrine ? { ...poitrine, largeur: 13, y: poitrine.y + (avecLogo ? 2.9 : 0) } : null
}

/** Cadre de chaque vêtement sur le mannequin (gauche, haut, largeur, hauteur, en pour cent). */
const CADRES: Record<string, [number, number, number, number]> = {
  tunique: [20, 18, 59, 32], polo: [25, 18, 50, 30], pantalon: [30, 39, 40, 51], 'pantalon-cargo': [30, 48, 40, 42],
  blouse: [20, 18, 60, 49], gilet: [20, 18, 59, 34], basket: [27, 88, 45, 7], sabot: [27, 88, 45, 7], calot: [41, 4, 18, 7],
}
/** Position et taille de fond qui étendent une photo sur le cadre du vêtement. */
export function placeDeLaPhoto(forme: string): { position: string, taille: string } {
  const [x, y, l, h] = CADRES[forme] ?? [0, 0, 100, 100]
  const part = (debut: number, etendue: number) => (etendue >= 100 ? 0 : (debut / (100 - etendue)) * 100)
  return { position: `${part(x, l).toFixed(2)}% ${part(y, h).toFixed(2)}%`, taille: `${l}% ${h}%` }
}

/** Le tissu d'un vêtement photographié : sa couleur, ou le motif wax. */
export function tissu(hex: string, couleur?: string | null): { fond: string, motif: string | null } {
  // Un noir pur efface les plis : on garde un peu de lumière.
  const fond = luminance(hex) < 0.02 ? melanger(hex, '#ffffff', 0.1) : hex
  if (!(couleur ?? '').toLowerCase().startsWith('wax')) return { fond, motif: null }
  const clair = melanger(hex, '#ffffff', 0.42)
  const accent = Number.parseInt(hex.slice(5, 7), 16) > Number.parseInt(hex.slice(1, 3), 16) ? '#f2b33d' : '#1c3f8f'
  const sombre = melanger(hex, '#0b0a1f', 0.45)
  const svg = `<svg xmlns='http://www.w3.org/2000/svg' width='40' height='40' viewBox='0 0 40 40'>`
    + `<g fill='none' stroke='${clair}' stroke-width='2'><circle cx='20' cy='20' r='13'/><circle cx='20' cy='20' r='8.5'/></g>`
    + `<circle cx='20' cy='20' r='5' fill='${accent}'/>`
    + `<g fill='${sombre}'><circle cx='0' cy='0' r='4'/><circle cx='40' cy='0' r='4'/><circle cx='0' cy='40' r='4'/><circle cx='40' cy='40' r='4'/></g></svg>`
  return { fond, motif: `url("data:image/svg+xml,${encodeURIComponent(svg).replace(/'/g, '%27')}")` }
}
