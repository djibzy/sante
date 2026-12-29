/**
 * Les outils de création (public/outils/) : des pages statiques, hors de l'application, ouvertes
 * par un lien ordinaire en page entière. Voir docs/outils-bibou.md.
 */
export const OUTIL_PAPETERIE = '/outils/papeterie/index.html'
export const OUTIL_MOCKUPS = '/outils/mockups/index.html'

/** Rayons dont les articles se voient dans l'outil des blouses. */
export const RAYONS_MOCKUPS = ['blouses-medicales', 'tuniques']

/** Produit de papeterie vers le document qui lui correspond dans l'outil. */
const DOCUMENTS: Record<string, string> = {
  'ordonnancier-a5': 'ordonnance',
  'cartes-de-visite': 'visite',
  'papier-a-en-tete': 'entete',
  'registre-de-consultations': 'registre',
  'registre-de-caisse': 'registre',
  'carnet-de-recus': 'recu',
  'carnet-bons-de-commande': 'commande',
}

/** Adresse de la papeterie sur le bon document, ou null si le produit n'y est pas. */
export function outilDuProduit(slug: string): string | null {
  const document = DOCUMENTS[slug]
  return document ? `${OUTIL_PAPETERIE}?doc=${document}` : null
}
