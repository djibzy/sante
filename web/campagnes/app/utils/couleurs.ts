/** Couleurs proposées pour une campagne : toutes gardent un texte blanc lisible (4,5:1 au moins). */
export const COULEURS_CAMPAGNE: { valeur: string; nom: string }[] = [
  { valeur: '#177a4a', nom: 'Vert' },
  { valeur: '#b01e2d', nom: 'Rouge' },
  { valeur: '#c2185b', nom: 'Rose' },
  { valeur: '#b4470b', nom: 'Orange' },
  { valeur: '#8a5a00', nom: 'Ocre' },
  { valeur: '#0e7490', nom: 'Turquoise' },
  { valeur: '#1d4e89', nom: 'Bleu' },
  { valeur: '#6b2c91', nom: 'Violet' },
  { valeur: '#334155', nom: 'Ardoise' },
]

/** Le contraste entre le blanc et une couleur « #rrggbb » (de 1 à 21), comme le calcule l'API. */
export function contrasteBlanc(couleur: string): number {
  if (!/^#[0-9a-f]{6}$/i.test(couleur)) return 21
  const canal = (i: number) => {
    const v = parseInt(couleur.slice(i, i + 2), 16) / 255
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4
  }
  const luminance = 0.2126 * canal(1) + 0.7152 * canal(3) + 0.0722 * canal(5)
  return 1.05 / (luminance + 0.05)
}
