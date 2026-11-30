/** Appels à l'API Campagnes depuis le navigateur (voir useApi, dans la charte commune). */
export function useApiCampagnes() {
  return useApi(useRuntimeConfig().public.apiCampagnes)
}
