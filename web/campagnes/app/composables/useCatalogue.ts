import type { Catalogue } from '~/types/campagnes'

/**
 * Les deux catalogues, lus d'un seul appel : les campagnes annoncées et leurs missions. Un
 * bénévole y voit ses inscriptions, un partenaire ce qu'il a proposé ; sans compte, tout le monde
 * lit la même chose.
 */
export function useCatalogue() {
  const { appeler } = useApiCampagnes()
  const { moi, charger: chargerMoi, utilisateur } = useMoi()
  const catalogue = useState<Catalogue | null>('catalogue', () => null)
  const erreur = ref('')

  const benevole = computed(() => moi.value?.role === 'benevole' || (!!moi.value?.casquette_benevole && !moi.value.second_facteur_manquant))
  const partenaire = computed(() => moi.value?.role === 'partenaire')

  async function charger() {
    await chargerMoi()
    erreur.value = ''
    const chemin = benevole.value ? '/espace-benevole/catalogue' : partenaire.value ? '/espace-partenaire/catalogue' : '/catalogue'
    try {
      catalogue.value = await appeler<Catalogue>(`/api/v1${chemin}`)
    } catch (e) {
      erreur.value = messageApi(e)
    }
  }
  onMounted(charger)
  // Une connexion ou une déconnexion change ce que l'on voit.
  watch(() => utilisateur.value?.id, (id, avant) => {
    if (id === avant) return
    catalogue.value = null
    void charger()
  })

  return { catalogue, erreur, charger, benevole, partenaire, moi, utilisateur }
}
