/** Accès à l'espace de l'équipe ; l'API vérifie aussi chaque rôle. */
export const GESTION = 'formation:admin'
export const RELECTURE = 'formation:relecteur'

export function useEquipe() {
  const { aLeRole, utilisateur } = useSession()
  const estGestionnaire = computed(() => aLeRole(GESTION))
  // Donné en propre : l'administrateur général ne relit pas à la place d'un professionnel.
  const estRelecteur = computed(() => utilisateur.value?.roles.includes(RELECTURE) ?? false)
  const autorise = computed(() => estGestionnaire.value || estRelecteur.value)
  return { autorise, estGestionnaire, estRelecteur }
}

/** Les packs déjà ouverts dans l'onglet : leurs écrans ont moins d'onglets qu'une classe. */
export const usePacksConnus = () => useState<string[]>('formation-packs', () => [])
export const useCommunautesConnues = () => useState<string[]>('formation-communautes', () => [])
