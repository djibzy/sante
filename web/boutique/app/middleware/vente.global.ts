// Dans la mini-app Telegram, la boutique ne sert qu'à vendre : les écrans de l'équipe n'y
// s'ouvrent pas (ils restent sur le site, avec leur connexion et leur second code).
export default defineNuxtRouteMiddleware((vers) => {
  if (import.meta.server) return
  const { actif } = useMiniApp()
  if (actif.value && PAGES_EQUIPE.some(p => vers.path === p || vers.path.startsWith(`${p}/`))) {
    return navigateTo('/')
  }
})
