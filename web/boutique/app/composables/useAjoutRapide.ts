import type { ProduitResume } from '~/types/catalogue'

/** Article choisi pour un ajout rapide depuis une liste (une seule fenêtre pour le site). */
export function useAjoutRapide() {
  const produit = useState<ProduitResume | null>('ajout-rapide', () => null)
  return {
    produit,
    ouvrir: (p: ProduitResume) => { produit.value = p },
    fermer: () => { produit.value = null },
  }
}
