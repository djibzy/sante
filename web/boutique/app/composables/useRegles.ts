/**
 * Règles de la boutique qui changent ce qu'elle promet : taux d'acompte des articles faits à la
 * demande, et SMS réellement envoyés ou non (sans compte SMS, la boutique ne les promet pas).
 * Un seul appel pour toute la page : la clé est partagée.
 */
export interface ReglesBoutique {
  acompte_pourcent: number
  validite_devis_jours: number
  sms_actifs: boolean
}

export async function useRegles() {
  const { data } = await useBoutiqueFetch<ReglesBoutique>('/api/v1/conditions-de-vente', { key: 'regles-boutique' })
  const acompte = computed(() => data.value?.acompte_pourcent ?? 0)
  return {
    regles: data,
    sms: computed(() => data.value?.sms_actifs ?? false),
    /** Une phrase sur le paiement, la même partout (accueil, bandeau, pied de page). */
    paiement: computed(() => acompte.value
      ? `Acompte de ${acompte.value} % pour les articles brodés à votre nom, le reste à la livraison.`
      : 'Rien à payer avant la livraison.'),
    suivi: computed(() => data.value?.sms_actifs
      ? 'Un SMS à chaque étape, et votre lien de suivi.'
      : 'Sur votre lien de suivi, à garder ou à envoyer sur WhatsApp.'),
  }
}
