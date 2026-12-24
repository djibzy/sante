/** Vrai quand l'annuaire a assez de centres dans chaque commune : avant, aucun site n'y envoie. */
export function useAnnuaireOuvert() {
  const { data } = useFetch<{ ouvert: boolean }>('/_yasal/annuaire', { key: 'annuaire-ouvert' })
  return computed(() => data.value?.ouvert === true)
}
