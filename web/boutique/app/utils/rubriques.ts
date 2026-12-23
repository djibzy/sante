import type { Couleur, ProduitResume } from '~/types/catalogue'

/** Les pièces d'une tenue, dans l'ordre où l'on s'habille (« Composer ma tenue », « Ma photo »). */
export type ClePiece = 'haut' | 'bas' | 'dessus' | 'chaussures' | 'calot'
export interface Rubrique { cle: ClePiece, titre: string, formes: string[] }
export const RUBRIQUES: Rubrique[] = [
  { cle: 'haut', titre: 'Haut', formes: ['tunique', 'polo', 'tshirt'] },
  { cle: 'bas', titre: 'Pantalon', formes: ['pantalon', 'pantalon-cargo'] },
  { cle: 'dessus', titre: 'Blouse ou gilet par-dessus', formes: ['blouse', 'gilet'] },
  { cle: 'chaussures', titre: 'Chaussures', formes: ['basket', 'sabot'] },
  { cle: 'calot', titre: 'Calot', formes: ['calot'] },
]
export const NOMS_FORMES: Record<string, string> = {
  tunique: 'Tunique', polo: 'Polo', tshirt: 'T-shirt', pantalon: 'Pantalon', 'pantalon-cargo': 'Pantalon cargo',
  blouse: 'Blouse', gilet: 'Gilet', basket: 'Baskets', sabot: 'Sabots', calot: 'Calot',
}

/**
 * Articles de la boutique les plus proches d'une couleur vue sur une photo, parmi les formes
 * demandées. La lumière d'une photo change une teinte : jusqu'à 9, c'est la même couleur à
 * l'œil ; jusqu'à 17, une couleur voisine ; au-delà, l'article n'est pas proposé.
 */
export const MEME_COULEUR = 9
export const COULEUR_VOISINE = 17
export interface ArticleProche { produit: ProduitResume, couleur: Couleur & { hex: string }, distance: number }
export function articlesProches(produits: ProduitResume[], formes: string[], hex: string, nombre = 3): ArticleProche[] {
  return produits
    .filter(p => p.vendable_en_ligne && formes.includes(formeArticle(p.rayon_slug, p.slug) ?? ''))
    .flatMap((produit) => {
      // Le motif wax ne se compare pas à une couleur unie.
      const teintes = produit.couleurs.filter((c): c is Couleur & { hex: string } => !!c.hex && !c.nom.toLowerCase().startsWith('wax'))
        .map(couleur => ({ produit, couleur, distance: ecart(couleur.hex, hex) }))
        .sort((a, b) => a.distance - b.distance)
      return teintes[0] ? [teintes[0]] : []
    })
    .filter(a => a.distance <= COULEUR_VOISINE)
    .sort((a, b) => a.distance - b.distance)
    .slice(0, nombre)
}
