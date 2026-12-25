// Le panier, le cadeau, les liens de suivi et les favoris sont relus depuis l'appareil une fois
// l'hydratation terminée (mise en page comprise) : le rendu du serveur et celui du
// navigateur coïncident.
export default defineNuxtPlugin(() => {
  const favoris = useFavoris()
  const { utilisateur } = useSession()
  onNuxtReady(() => {
    usePanier().restaurer()
    favoris.restaurer()
    // Avec un compte, les favoris suivent la personne d'un appareil à l'autre.
    watch(() => utilisateur.value?.id, (compte, avant) => {
      if (compte) void favoris.reprendreDuCompte()
      else if (avant) favoris.oublierLeCompte()
    }, { immediate: true })
    const { cadeau, restaurer, retenir } = useCadeau()
    restaurer()
    watch(cadeau, retenir, { deep: true })
  })
})
