// Ouverte depuis Telegram ? La boutique passe en mini-app de vente (voir useMiniApp). Lu une fois
// la page montée : la page rendue par le serveur et celle du navigateur restent identiques.
export default defineNuxtPlugin((nuxtApp) => {
  const { initData } = useMiniApp()
  nuxtApp.hook('app:mounted', () => {
    initData.value ||= lireInitData()
  })
})
