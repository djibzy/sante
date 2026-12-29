/**
 * Les liens généraux vers les outils (papeterie, mockups) se montrent au public quand le serveur le
 * dit (OUTILS_OUVERTS), et toujours au propriétaire en mode aperçu. La fiche d'un article en ligne,
 * elle, montre son outil sans ce réglage : la publier suffit.
 * Jamais dans la mini-app Telegram : sur le web, elle vit dans un cadre où ces pages ne peuvent pas
 * s'afficher.
 */
export function useOutilsOuverts(fiche = false) {
  const ouverts = fiche || String(useRuntimeConfig().public.outilsOuverts ?? '') === 'true'
  const { actif: miniApp } = useMiniApp()
  const { actif: apercu } = useApercu()
  return computed(() => (ouverts || apercu.value) && !miniApp.value)
}
