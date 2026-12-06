import type { Autorisation, Moi } from '~/types/equipe'

/**
 * Le poste de la personne connectée et ce qu'il permet dans la gestion. Sert à cacher ce qui
 * serait refusé : l'API vérifie elle-même chaque autorisation.
 */
export function useDroits() {
  const { utilisateur, aLeRole } = useSession()
  const { appeler } = useApiBoutique()
  const etat = useState<{ compte: string, moi: Moi } | null>('droits-gestion', () => null)

  async function charger() {
    const compte = utilisateur.value?.id
    if (!compte || !aLeRole('boutique:admin')) {
      etat.value = null
      return
    }
    if (etat.value?.compte === compte) return
    try {
      etat.value = { compte, moi: await appeler<Moi>('/api/v1/admin/moi') }
    } catch {
      etat.value = null // l'API refusera ce qui n'est pas permis
    }
  }

  const moi = computed(() => (etat.value?.compte === utilisateur.value?.id ? etat.value?.moi : null) ?? null)
  /** Tant que le poste n'est pas connu, rien n'est caché. */
  const peut = (...autorisations: Autorisation[]) =>
    !moi.value || autorisations.some(a => moi.value!.autorisations.includes(a))

  return { moi, peut, charger }
}
