import type { ProduitResume } from '~/types/catalogue'

/**
 * Espace « Offrir » : cartes, coffrets et familles d'idées. Un coffret est fait d'articles de la
 * boutique, sans taille à deviner ; son prix est la somme de leurs prix, et il ne paraît que si
 * tous ses articles sont proposés.
 */
export type CleCarte = 'merci' | 'bravo' | 'anniversaire' | 'fete'
export interface ModeleCarte { cle: CleCarte, titre: string, exemple: string }
// Les dessins (public/cartes) et les titres sont ceux que la boutique imprime : boutique.commandes.cadeau.
export const CARTES: ModeleCarte[] = [
  { cle: 'merci', titre: 'Merci', exemple: 'Merci pour ta patience, tes nuits de garde et ton sourire.' },
  { cle: 'bravo', titre: 'Bravo', exemple: 'Bravo pour ton diplôme ! Toute la famille est fière de toi.' },
  { cle: 'anniversaire', titre: 'Joyeux anniversaire', exemple: 'Joyeux anniversaire à toi qui prends soin de tout le monde.' },
  { cle: 'fete', titre: 'Bonne fête', exemple: 'Bonne fête à toi qui veilles sur nous, le jour comme la nuit.' },
]
export const MESSAGE_MAX = 300
export const LIGNES_MAX = 8

/** Ce que la carte peut imprimer : sans émojis (comme le serveur). */
export function imprimable(texte: string): string {
  return texte.replace(/[\p{Extended_Pictographic}\u{1F1E6}-\u{1F1FF}\u{1F3FB}-\u{1F3FF}\u200D\uFE0F]/gu, '')
}

export interface Coffret { cle: string, nom: string, texte: string, teinte: string, articles: string[] }
export const COFFRETS: Coffret[] = [
  { cle: 'petite-attention', nom: 'La petite attention', texte: 'Un calot en wax et un badge à son nom.', teinte: 'peche', articles: ['calot-wax', 'badge-porte-nom'] },
  { cle: 'calot-et-montre', nom: 'Le duo de la garde', texte: 'Un calot brodé à son prénom et la montre à clip.', teinte: 'menthe', articles: ['calot-brode', 'montre-infirmiere'] },
  { cle: 'premiere-garde', nom: 'La première garde', texte: 'Pour un diplôme ou un premier poste : montre, trousse et badge gravé.', teinte: 'rose', articles: ['montre-infirmiere', 'trousse-du-soignant', 'badge-porte-nom'] },
  { cle: 'grand-coffret', nom: 'Le grand coffret', texte: 'Tout ce qui sert chaque jour : calot brodé, montre, trousse et badge.', teinte: 'lilas', articles: ['calot-brode', 'montre-infirmiere', 'trousse-du-soignant', 'badge-porte-nom'] },
]

/** Ce que l'équipe a écrit dans la gestion : une clé remplace un coffret du site, ou le cache. */
export interface CoffretEcrit extends Omit<Coffret, 'cle'> { id: string, cle: string | null, position: number, est_visible: boolean }
export interface CoffretsEcrits { coffrets: CoffretEcrit[], masques: string[] }
export function coffretsAOffrir(ecrits: CoffretsEcrits | null | undefined): Coffret[] {
  const liste = ecrits?.coffrets ?? []
  const duSite = COFFRETS.filter(c => !ecrits?.masques.includes(c.cle)).map((c) => {
    const nouveau = liste.find(e => e.cle === c.cle)
    return nouveau ? { ...nouveau, cle: c.cle } : c
  })
  return [...duSite, ...liste.filter(e => !COFFRETS.some(c => c.cle === e.cle)).map(e => ({ ...e, cle: e.cle ?? e.id }))]
}

export interface FamilleCadeau { cle: string, nom: string, formes: string[], teinte: string }
export const FAMILLES_CADEAUX: FamilleCadeau[] = [
  { cle: 'calots', nom: 'Calots', formes: ['calot'], teinte: 'rose' },
  { cle: 'montres', nom: 'Montres à clip', formes: ['montre'], teinte: 'menthe' },
  { cle: 'badges', nom: 'Badges', formes: ['badge', 'porte-badge', 'tour-de-cou'], teinte: 'lilas' },
  { cle: 'rangement', nom: 'Trousses', formes: ['trousse', 'organisateur'], teinte: 'peche' },
  { cle: 'sacs', nom: 'Sacs', formes: ['sac-cabas', 'sac-a-dos'], teinte: 'rose' },
  { cle: 'pause', nom: 'La pause', formes: ['gourde', 'tasse', 'sac-repas'], teinte: 'menthe' },
  { cle: 'papeterie', nom: 'Carnets et stylos', formes: ['carnet', 'agenda', 'stylos'], teinte: 'lilas' },
  { cle: 'chaussettes', nom: 'Chaussettes', formes: ['chaussettes'], teinte: 'peche' },
  { cle: 'instruments', nom: 'Instruments', formes: ['thermometre'], teinte: 'menthe' },
]

export const formeDe = (p: ProduitResume) => formeArticle(p.rayon_slug, p.slug)
export const teinteDe = (p: ProduitResume) => p.couleurs.find(c => c.hex)?.hex ?? TEINTES_OBJETS[formeDe(p) ?? ''] ?? '#9fc9ea'

/** S'offre sans connaître la taille : un accessoire, un calot ou un petit instrument, avec son prix. */
export function estOffrable(p: ProduitResume): boolean {
  return p.vendable_en_ligne && p.prix_public !== null && !p.tailles.length
    && (p.rayon_slug === 'accessoires' || ['calot', 'thermometre'].includes(formeDe(p) ?? ''))
}
