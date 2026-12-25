/**
 * Texte brodé à la demande (comme le service : boutique.broderie) : une ligne pour le nom, une
 * pour la fonction, chacune de 30 signes au plus, gardées ensemble « Nom, fonction ». Sans fil ni
 * écriture choisis, l'atelier décide.
 */
export const SIGNES_PAR_LIGNE = 30

export type CouleurFil = 'blanc' | 'noir' | 'marine' | 'bleu' | 'vert' | 'bordeaux' | 'rose' | 'dore'
export type Ecriture = 'classique' | 'baton' | 'cursive'

export const FILS: { code: CouleurFil, nom: string, hex: string }[] = [
  { code: 'blanc', nom: 'Blanc', hex: '#ffffff' },
  { code: 'noir', nom: 'Noir', hex: '#1b1b1f' },
  { code: 'marine', nom: 'Bleu marine', hex: '#1b1a4a' },
  { code: 'bleu', nom: 'Bleu roi', hex: '#1f4fc0' },
  { code: 'vert', nom: 'Vert', hex: '#1d6b47' },
  { code: 'bordeaux', nom: 'Bordeaux', hex: '#7a1f35' },
  { code: 'rose', nom: 'Rose', hex: '#d9527c' },
  { code: 'dore', nom: 'Doré', hex: '#b8862b' },
]
export const ECRITURES: { code: Ecriture, nom: string }[] = [
  { code: 'classique', nom: 'Classique' },
  { code: 'baton', nom: 'Bâton' },
  { code: 'cursive', nom: 'Cursive' },
]

/** « Aminata Traoré, sage-femme » : une virgule dans le nom couperait la ligne au mauvais endroit. */
export function texteBrode(nom: string, fonction: string): string {
  const propre = (v: string) => v.replace(/\s+/g, ' ').trim()
  const n = propre(nom.replace(/,/g, ' '))
  const f = propre(fonction)
  return n && f ? `${n}, ${f}` : n || f
}

/** Le nom, puis la fonction (vide sans virgule). */
export function lignesBrodees(texte: string | null | undefined): [string, string] {
  const [nom = '', ...suite] = (texte ?? '').split(',')
  return [nom.trim(), suite.join(',').trim()]
}

/** « fil doré, écriture cursive », ou vide quand l'atelier décide. */
export function finition(fil?: CouleurFil | null, ecriture?: Ecriture | null): string {
  return [
    fil && `fil ${FILS.find(f => f.code === fil)?.nom.toLowerCase() ?? fil}`,
    ecriture && `écriture ${ECRITURES.find(e => e.code === ecriture)?.nom.toLowerCase() ?? ecriture}`,
  ].filter(Boolean).join(', ')
}

/** Le fil choisi, sinon celui que l'atelier prendrait : foncé sur un tissu clair, blanc ailleurs. */
export function teinteDuFil(fil: CouleurFil | null | undefined, tissu: string): string {
  return FILS.find(f => f.code === fil)?.hex ?? (estClaire(tissu) ? '#1b1a4a' : '#ffffff')
}

/** Contraste entre deux couleurs (WCAG), de 1 (la même) à 21. */
export function contraste(a: string, b: string): number {
  const [clair, sombre] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number]
  return (clair + 0.05) / (sombre + 0.05)
}
/** En dessous, le nom brodé se lit mal à un mètre. */
export const filPeuVisible = (fil: CouleurFil | null | undefined, tissu: string | null) =>
  !!fil && !!tissu && HEXA.test(tissu) && contraste(teinteDuFil(fil, tissu), tissu) < 2
