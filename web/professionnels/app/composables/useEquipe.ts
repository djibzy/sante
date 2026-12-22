/** Accès à l'espace de l'équipe ; l'API vérifie aussi chaque rôle. */
export const GESTION = 'professionnels:admin'
export const MODERATION = 'professionnels:moderateur'

export function useEquipe() {
  const { aLeRole, utilisateur } = useSession()
  const estGestionnaire = computed(() => aLeRole(GESTION))
  // Donné en propre : l'administrateur général ne lit pas un diplôme sans avoir été désigné.
  const estModerateur = computed(() => utilisateur.value?.roles.includes(MODERATION) ?? false)
  const autorise = computed(() => estGestionnaire.value || estModerateur.value)
  return { autorise, estGestionnaire, estModerateur }
}
