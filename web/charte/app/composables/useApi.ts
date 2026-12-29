/**
 * Appels à l'API d'un produit depuis le navigateur, avec le jeton de la session s'il existe.
 * Jeton d'accès expiré (15 minutes) : il est renouvelé une fois, puis l'appel est rejoué.
 */
export interface OptionsAppel {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  body?: Record<string, unknown> | FormData
  query?: Record<string, unknown>
  responseType?: 'blob'
}

/**
 * Vrai quand une API a refusé un écran d'équipe parce que la session a été ouverte sans le second
 * code (réglage « …_SECOND_FACTEUR_EXIGE ») : l'écran propose alors de l'activer.
 */
export function useSecondCodeExige() {
  return useState('second-code-exige', () => false)
}

export function useApi(baseURL: string) {
  const { jeton, rafraichir } = useSession()
  const secondCodeExige = useSecondCodeExige()
  const accord = useAccordDemande()

  function entetes(): Record<string, string> {
    return jeton.value ? { Authorization: `Bearer ${jeton.value}` } : {}
  }

  async function appeler<T>(chemin: string, options: OptionsAppel = {}): Promise<T> {
    const essai = () => $fetch(chemin, { baseURL, ...options, headers: entetes() }) as Promise<T>
    try {
      return await essai()
    } catch (e) {
      const statut = (e as { status?: number }).status
      if (statut === 401 && jeton.value) {
        await rafraichir()
        return await essai()
      }
      const detail = (e as { data?: { detail?: { code?: unknown } } }).data?.detail
      if (statut === 403 && detail?.code === 'second_facteur_exige') secondCodeExige.value = true
      if (accordDemande(e)) accord.value = accordDemande(e)
      throw options.responseType === 'blob' ? await erreurLisible(e) : e
    }
  }

  /** Un fichier refusé : l'explication de l'API arrive elle aussi sous forme de fichier. */
  async function erreurLisible(e: unknown): Promise<unknown> {
    const { data, status } = e as { data?: unknown, status?: number }
    if (!(data instanceof Blob)) return e
    try {
      return Object.assign(new Error('refus'), { status, statusCode: status, data: JSON.parse(await data.text()) as unknown })
    } catch {
      return e
    }
  }

  /** Télécharge un fichier protégé par la session (PDF, CSV). */
  async function telecharger(chemin: string, nomFichier: string) {
    const blob = await appeler<Blob>(chemin, { responseType: 'blob' })
    const lien = document.createElement('a')
    lien.href = URL.createObjectURL(blob)
    lien.download = nomFichier
    lien.click()
    setTimeout(() => URL.revokeObjectURL(lien.href), 60_000)
  }

  return { appeler, telecharger, url: (chemin: string) => `${baseURL}${chemin}` }
}
