/** Appels à l'API de l'annuaire : par le réseau interne depuis le serveur, avec la session depuis
 * le navigateur (voir useApi, dans la charte commune). */
export function useApiAnnuaire() {
  const config = useRuntimeConfig()
  return useApi(import.meta.server
    ? (config.apiAnnuaireInterne as string) || config.public.apiAnnuaire
    : config.public.apiAnnuaire)
}
