import type { ReglagesPublics } from '~/types/formation'

/** Les textes écrits par l'équipe (responsable, contact, conditions…), lus sans compte. */
export function useReglagesPublics() {
  const { appeler } = useApiFormation()
  const reglages = ref<ReglagesPublics | null>(null)
  const erreur = ref('')
  onMounted(async () => {
    try {
      reglages.value = await appeler<ReglagesPublics>('/api/v1/reglages')
    } catch (e) {
      erreur.value = messageErreur(e)
    }
  })
  return { reglages, erreur }
}
