import type { UseFetchOptions } from '#app'

/** Appel à l'API de la boutique : adresse interne côté serveur, publique dans le navigateur.
 *
 * En mode aperçu (useApercu), la page est construite dans le navigateur : l'appel porte
 * « ?apercu=1 » et la session, une fois reprise, pour que l'API ajoute le catalogue d'essai. */
export function useBoutiqueFetch<T>(chemin: string | (() => string), options: UseFetchOptions<T> = {}) {
  const config = useRuntimeConfig()
  const baseURL = import.meta.server
    ? (config.apiBoutiqueInterne as string) || config.public.apiBoutique
    : config.public.apiBoutique
  const { demande } = useApercu()
  if (!demande.value || import.meta.server) {
    return useFetch(chemin, { baseURL, ...options } as UseFetchOptions<T>)
  }
  const { jeton, attendre, rafraichir } = useSession()
  const query = computed(() => ({ ...(toValue(options.query as MaybeRefOrGetter<Record<string, unknown>> | undefined) ?? {}), apercu: '1' }))
  return useFetch(chemin, {
    baseURL,
    ...options,
    query,
    async onRequest({ options: requete }) {
      await attendre()
      if (!jeton.value) return
      const entetes = new Headers(requete.headers as HeadersInit | undefined)
      entetes.set('Authorization', `Bearer ${jeton.value}`)
      requete.headers = entetes
    },
    // Jeton d'accès expiré (15 minutes) : renouvelé, puis l'appel est rejoué une fois.
    async onResponseError({ response }) {
      if (response.status === 401 && jeton.value) await rafraichir()
    },
    retry: 1,
    retryStatusCodes: [401],
  } as UseFetchOptions<T>)
}
