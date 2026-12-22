/** Accès à l'écran de l'équipe du marché ; l'API vérifie aussi le rôle. */
export function useEquipe() {
  const { aLeRole } = useSession()
  return { autorise: computed(() => aLeRole('marche:admin')) }
}
