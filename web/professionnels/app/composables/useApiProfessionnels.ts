/** Appels à l'API Professionnels depuis le navigateur (voir useApi, dans la charte commune). */
export function useApiProfessionnels() {
  return useApi(useRuntimeConfig().public.apiProfessionnels)
}
