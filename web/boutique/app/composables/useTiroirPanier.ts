/**
 * Panier qui s'ouvre sur le côté après un ajout : le client voit ce qu'il vient de prendre, son
 * panier, et ce qui va avec, sans quitter la page. Un seul tiroir pour tout le site (layout).
 */
export interface AjoutAnnonce {
  slug: string
  nom: string
  variante: string | null
  quantite: number
}

export function useTiroirPanier() {
  const ajout = useState<AjoutAnnonce | null>('tiroir-panier', () => null)
  function ouvrir(annonce: AjoutAnnonce) {
    ajout.value = annonce
  }
  function fermer() {
    ajout.value = null
  }
  return { ajout, ouvrir, fermer }
}
