import type { UseFetchOptions } from '#app'

/** Appels à l'API du marché depuis le navigateur, avec la session si elle existe. */
export function useApiMarche() {
  return useApi(useRuntimeConfig().public.apiMarche)
}

/** Lecture du catalogue public : adresse interne côté serveur, publique dans le navigateur. */
export function useMarcheFetch<T>(chemin: string | (() => string), options: UseFetchOptions<T> = {}) {
  const config = useRuntimeConfig()
  const baseURL = import.meta.server
    ? (config.apiMarcheInterne as string) || config.public.apiMarche
    : config.public.apiMarche
  return useFetch(chemin, { baseURL, ...options } as UseFetchOptions<T>)
}

/** Les photos des vendeurs et l'image du mannequin sont servies par l'API ; les photos de Bibou ont
 * déjà leur adresse complète. */
export function useAdressePhoto() {
  const base = useRuntimeConfig().public.apiMarche
  return (photo: string) => (photo.startsWith('/') ? `${base}${photo}` : photo)
}
