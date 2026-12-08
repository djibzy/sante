/**
 * Numéro WhatsApp de la boutique (chiffres seuls, avec l'indicatif) : celui que le propriétaire a
 * réglé dans la gestion, sinon celui de la configuration (NUXT_PUBLIC_WHATSAPP). Un seul appel
 * pour toute la page : la clé est partagée ; la gestion la rafraîchit après un changement.
 */
export const CLE_REGLAGES = 'reglages-boutique'

export async function useWhatsapp() {
  const config = useRuntimeConfig()
  const { data } = await useBoutiqueFetch<{ whatsapp: string | null }>('/api/v1/reglages', { key: CLE_REGLAGES })
  const numero = computed(() => data.value?.whatsapp || String(config.public.whatsapp ?? ''))
  return { numero }
}
