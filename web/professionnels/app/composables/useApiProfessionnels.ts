import type { UseFetchOptions } from '#app'

/** Appels à l'API Professionnels depuis le navigateur (voir useApi, dans la charte commune). */
export function useApiProfessionnels() {
  return useApi(useRuntimeConfig().public.apiProfessionnels)
}

/** Lecture du catalogue public : adresse interne côté serveur, publique dans le navigateur. */
export function useCatalogueFetch<T>(chemin: string, options: UseFetchOptions<T> = {}) {
  const config = useRuntimeConfig()
  const baseURL = import.meta.server
    ? (config.apiProfessionnelsInterne as string) || config.public.apiProfessionnels
    : config.public.apiProfessionnels
  return useFetch(chemin, { baseURL, ...options } as UseFetchOptions<T>)
}
