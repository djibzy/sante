/** Emplacements du logo du client sur la tenue (comme le service : boutique.logos). */
export type Emplacement = 'poitrine' | 'dos' | 'manche'

export const LIBELLES_EMPLACEMENT: Record<Emplacement, string> = {
  poitrine: 'Poitrine, côté cœur',
  dos: 'Dos',
  manche: 'Manche gauche',
}

export function libelleEmplacement(code: string | null | undefined): string {
  return LIBELLES_EMPLACEMENT[(code ?? 'poitrine') as Emplacement]?.toLowerCase() ?? String(code)
}

/** Logo choisi sur la fiche, avant d'aller au panier. */
export interface LogoChoisi {
  jeton: string
  emplacement: Emplacement
  apercu: string // adresse locale (blob:) du fichier choisi, pour l'aperçu
  vignette: string | null // petite image gardée avec le panier
  nom: string
}
