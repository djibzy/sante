/**
 * Page ouverte par un lien secret (structure, partenaire) : la clé de l'adresse dit qui lit. Les
 * données se lisent dans le navigateur, jamais pendant le rendu : elles n'entrent dans aucun cache.
 */
export function usePageDuLien<T>(chemin: () => string) {
  const route = useRoute()
  const { appeler, url } = useApiPrestations()
  const cle = computed(() => (typeof route.query.cle === 'string' ? route.query.cle : ''))
  const donnees = ref<T | null>(null) as Ref<T | null>
  const erreur = ref('')
  const envoi = ref(false)

  async function charger() {
    if (!cle.value) return
    try {
      donnees.value = await appeler<T>(chemin(), { query: { cle: cle.value } })
    } catch (e) {
      erreur.value = (e as { status?: number }).status === 404
        ? 'Ce lien ne marche plus : un nouveau l\'a remplacé. Ouvrez le dernier reçu, ou appelez-nous.'
        : messageErreur(e)
    }
  }

  /** Envoie une réponse ; la page se met à jour avec ce que l'API renvoie. */
  async function repondre(suite: string, body?: Record<string, unknown>): Promise<boolean> {
    erreur.value = ''
    envoi.value = true
    try {
      donnees.value = await appeler<T>(`${chemin()}${suite}`, { method: 'POST', body, query: { cle: cle.value } })
      return true
    } catch (e) {
      erreur.value = messageErreur(e)
      return false
    } finally {
      envoi.value = false
    }
  }

  /** Adresse d'un PDF, clé comprise : elle s'ouvre dans le navigateur du téléphone. */
  const pdf = (suite: string) => `${url(suite)}?cle=${encodeURIComponent(cle.value)}`
  onMounted(charger)
  return { cle, donnees, erreur, envoi, repondre, pdf }
}
