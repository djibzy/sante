import type { Evenement } from '~/types/campagnes'

/**
 * Le programme des webinaires, exposés et lives, le même pour tous ; avec un compte, quel que soit
 * son rôle, mes inscriptions s'y ajoutent, et avec elles le lien pour rejoindre.
 */
export function useEvenements() {
  const { appeler } = useApiCampagnes()
  const { attendre, utilisateur } = useSession()
  const evenements = useState<Evenement[] | null>('evenements', () => null)
  const erreur = ref('')

  async function charger() {
    await attendre()
    erreur.value = ''
    try {
      const [programme, miens] = await Promise.all([
        appeler<{ evenements: Evenement[] }>('/api/v1/evenements'),
        utilisateur.value ? appeler<Evenement[]>('/api/v1/moi/evenements') : [],
      ])
      const lesMiens = new Map(miens.map(e => [e.id, e]))
      evenements.value = programme.evenements.map(e => lesMiens.get(e.id) ?? e)
    } catch (e) {
      erreur.value = messageApi(e)
    }
  }
  onMounted(charger)
  // Une connexion ou une déconnexion change mes inscriptions.
  watch(() => utilisateur.value?.id, (id, avant) => {
    if (id === avant) return
    evenements.value = null
    void charger()
  })
  const mesInscriptions = computed(() => (evenements.value ?? []).filter(e => e.inscrit && (aVenir(e) || (e.etat === 'annule' && e.jour >= aujourdHui()))))

  return { evenements, erreur, charger, mesInscriptions, utilisateur }
}
