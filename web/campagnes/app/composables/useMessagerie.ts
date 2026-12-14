/**
 * Pastille des messages à lire, dans l'en-tête : relue toutes les 30 secondes tant que la page
 * est visible, et aussitôt qu'elle redevient visible. Une seule relève pour toute l'application.
 */
let minuterie: ReturnType<typeof setInterval> | null = null

export function useMessagerie() {
  const { appeler } = useApiCampagnes()
  const nonLus = useState('messagerie-non-lus', () => 0)

  async function relire() {
    if (typeof document !== 'undefined' && document.visibilityState === 'hidden') return
    try {
      nonLus.value = (await appeler<{ non_lus: number }>('/api/v1/messagerie/non-lus')).non_lus
    } catch {
      // Hors connexion : la pastille garde sa dernière valeur.
    }
  }

  function suivre() {
    if (minuterie || typeof window === 'undefined') return
    void relire()
    minuterie = setInterval(relire, 30_000)
    document.addEventListener('visibilitychange', relire)
  }

  function arreter() {
    if (minuterie) clearInterval(minuterie)
    minuterie = null
    if (typeof document !== 'undefined') document.removeEventListener('visibilitychange', relire)
    nonLus.value = 0
  }

  return { nonLus, relire, suivre, arreter }
}
