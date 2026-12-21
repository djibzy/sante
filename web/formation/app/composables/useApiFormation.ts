/** Appels à l'API Formation depuis le navigateur (voir useApi, dans la charte commune). */
export function useApiFormation() {
  return useApi(useRuntimeConfig().public.apiFormation)
}
