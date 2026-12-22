// Ouverte depuis Telegram ? Les données se lisent avant que le routeur démarre : il réécrit le
// « # » de l'adresse en le décodant, et leur signature ne serait plus lisible. La boutique ne
// passe en mini-app de vente (voir useMiniApp) qu'une fois la page montée : la page rendue par le
// serveur et celle du navigateur restent identiques.
export default defineNuxtPlugin({
  name: 'telegram',
  enforce: 'pre',
  setup(nuxtApp) {
    const donnees = lireInitData()
    const { initData } = useMiniApp()
    nuxtApp.hook('app:mounted', () => {
      initData.value ||= donnees
    })
  },
})
