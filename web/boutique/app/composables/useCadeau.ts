import type { CleCarte } from '~/utils/cadeaux'

/**
 * La commande en cours est un cadeau : à qui il est remis, et la carte. Gardé sur l'appareil avec
 * le panier (plugins/panier.client.ts), effacé une fois la commande envoyée.
 */
export interface CadeauPrepare {
  actif: boolean
  destinataire: string
  telephone: string
  carte: CleCarte
  message: string
  signature: string
}
const CLE = 'bibou-cadeau'
const vierge = (): CadeauPrepare => ({ actif: false, destinataire: '', telephone: '', carte: 'merci', message: '', signature: '' })

export function useCadeau() {
  const cadeau = useState<CadeauPrepare>('cadeau', vierge)

  function restaurer() {
    try {
      const garde = JSON.parse(localStorage.getItem(CLE) ?? 'null') as Partial<CadeauPrepare> | null
      if (garde) cadeau.value = { ...vierge(), ...garde }
      if (!CARTES.some(c => c.cle === cadeau.value.carte)) cadeau.value.carte = 'merci'
    } catch { /* stockage indisponible : le cadeau vaut pour cette visite */ }
  }
  function retenir() {
    try {
      localStorage.setItem(CLE, JSON.stringify(cadeau.value))
    } catch { /* de même */ }
  }
  function oublier() {
    cadeau.value = vierge()
    try {
      localStorage.removeItem(CLE)
    } catch { /* de même */ }
  }
  /** Ce que l'API attend ; vide pour un achat pour soi. */
  const demande = computed(() => {
    const c = cadeau.value
    return c.actif
      ? { destinataire: c.destinataire.trim(), telephone: c.telephone.trim() || null, carte: c.carte, message: c.message, signature: c.signature }
      : null
  })
  return { cadeau, demande, restaurer, retenir, oublier }
}
