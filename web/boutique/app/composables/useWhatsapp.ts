/**
 * Réglages publics de la boutique, réglés par le propriétaire dans la gestion : numéro WhatsApp
 * (chiffres seuls, avec l'indicatif), livraison offerte, délai d'échange. Un seul appel pour toute
 * la page : la clé est partagée ; la gestion la rafraîchit après un changement.
 */
export const CLE_REGLAGES = 'reglages-boutique'

export interface ReglagesBoutique {
  whatsapp: string | null
  livraison_offerte_des?: number | null // vide : pas de livraison offerte
  echange_jours?: number | null // 0 : pas d'échange ; vide : règle pas encore fixée
}

export async function useReglagesBoutique() {
  const { data } = await useBoutiqueFetch<ReglagesBoutique>('/api/v1/reglages', { key: CLE_REGLAGES })
  return {
    reglages: data,
    livraisonOfferteDes: computed(() => data.value?.livraison_offerte_des ?? null),
    echangeJours: computed(() => data.value?.echange_jours ?? null),
  }
}

/** Numéro WhatsApp : celui de la gestion, sinon celui de la configuration (NUXT_PUBLIC_WHATSAPP). */
export async function useWhatsapp() {
  const config = useRuntimeConfig()
  const { reglages } = await useReglagesBoutique()
  const numero = computed(() => reglages.value?.whatsapp || String(config.public.whatsapp ?? ''))
  return { numero }
}
