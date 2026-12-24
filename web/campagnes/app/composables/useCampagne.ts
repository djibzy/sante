import type { Campagne } from '~/types/campagnes'

/** La campagne de la page (/campagnes/CA-101/…), gardée d'un onglet à l'autre. */
export function useCampagne() {
  const route = useRoute()
  const reference = computed(() => String(route.params.reference ?? '').toUpperCase())
  const { appeler } = useApiCampagnes()
  const campagne = useState<Campagne | null>('campagne', () => null)
  // Partagée : la page et la rubrique ouverte montrent la même erreur.
  const erreurCampagne = useState('campagne-erreur', () => '')

  async function chargerCampagne() {
    if (campagne.value?.reference !== reference.value) {
      campagne.value = null
      erreurCampagne.value = ''
    }
    try {
      campagne.value = await appeler<Campagne>(`/api/v1/campagnes/${reference.value}`)
      erreurCampagne.value = ''
    } catch (e) {
      erreurCampagne.value = messageApi(e)
    }
  }

  return { reference, campagne, chargerCampagne, erreurCampagne }
}
