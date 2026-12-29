/**
 * Les liens vers les outils (papeterie, mockups) ne se montrent que lorsque le serveur le dit
 * (OUTILS_OUVERTS) : tant que le panier n'est pas relié, une commande passée dans un outil reste
 * dans le navigateur du client et n'arrive à personne. Jamais dans la mini-app Telegram : sur le
 * web, elle vit dans un cadre où ces pages ne peuvent pas s'afficher.
 */
export function useOutilsOuverts() {
  const ouverts = String(useRuntimeConfig().public.outilsOuverts ?? '') === 'true'
  const { actif } = useMiniApp()
  return computed(() => ouverts && !actif.value)
}
