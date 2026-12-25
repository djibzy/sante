/**
 * Réglages publics de la boutique, réglés par le propriétaire dans la gestion : numéro WhatsApp
 * (chiffres seuls, avec l'indicatif), livraison offerte, délai d'échange, réseaux sociaux. Un seul appel pour toute
 * la page : la clé est partagée ; la gestion la rafraîchit après un changement.
 */
export const CLE_REGLAGES = 'reglages-boutique'

/** Où un message vocal peut être écouté. */
export type PlaceVocale = 'accueil' | 'taille' | 'commande'

export interface ReglagesBoutique {
  whatsapp: string | null
  livraison_offerte_des?: number | null // vide : pas de livraison offerte
  echange_jours?: number | null // 0 : pas d'échange ; vide : règle pas encore fixée
  reseaux?: Reseaux
  messages_vocaux?: Partial<Record<PlaceVocale, string>> // aides en bambara enregistrées par l'équipe
  parrainage_pourcent?: number | null // vide : pas de parrainage
  coordonnees?: { adresse: string | null, horaires: string | null, itineraire: string | null }
}

/** Pages de la boutique sur les réseaux sociaux ; vide : le réseau n'est pas montré. */
export const RESEAUX = ['facebook', 'instagram', 'tiktok', 'youtube', 'linkedin'] as const
export type Reseau = typeof RESEAUX[number]
export type Reseaux = Partial<Record<Reseau, string | null>>
export const NOMS_RESEAUX: Record<Reseau, string> = {
  facebook: 'Facebook', instagram: 'Instagram', tiktok: 'TikTok', youtube: 'YouTube', linkedin: 'LinkedIn',
}

export async function useReglagesBoutique() {
  const config = useRuntimeConfig()
  const { data } = await useBoutiqueFetch<ReglagesBoutique>('/api/v1/reglages', { key: CLE_REGLAGES })
  return {
    reglages: data,
    livraisonOfferteDes: computed(() => data.value?.livraison_offerte_des ?? null),
    echangeJours: computed(() => data.value?.echange_jours ?? null),
    /** Adresse et horaires de la gestion, sinon ceux de la configuration du serveur. */
    coordonnees: computed(() => {
      const c = data.value?.coordonnees
      return {
        adresse: c?.adresse || String(config.public.adresse || '') || 'Bamako, Mali',
        horaires: c?.horaires || String(config.public.horaires || '') || null,
        itineraire: c?.itineraire ?? null,
      }
    }),
    reseaux: computed(() => RESEAUX
      .map(nom => ({ nom, titre: NOMS_RESEAUX[nom], lien: data.value?.reseaux?.[nom] ?? null }))
      .filter((r): r is { nom: Reseau, titre: string, lien: string } => Boolean(r.lien))),
  }
}

/** Numéro WhatsApp : celui de la gestion, sinon celui de la configuration (NUXT_PUBLIC_WHATSAPP). */
export async function useWhatsapp() {
  const config = useRuntimeConfig()
  const { reglages } = await useReglagesBoutique()
  const numero = computed(() => reglages.value?.whatsapp || String(config.public.whatsapp ?? ''))
  return { numero }
}
