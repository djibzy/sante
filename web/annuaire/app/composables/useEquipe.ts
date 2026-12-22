/** Accès à l'espace de l'équipe ; l'API vérifie aussi chaque rôle. */
export function useEquipe() {
  const { aLeRole } = useSession()
  const estGestionnaire = computed(() => aLeRole('annuaire:admin'))
  const autorise = computed(() => estGestionnaire.value || aLeRole('annuaire:verificateur'))
  return { autorise, estGestionnaire }
}
