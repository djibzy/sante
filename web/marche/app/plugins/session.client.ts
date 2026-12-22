// Au chargement : le panier de l'appareil une fois la page prête (le serveur ne le connaît pas),
// et la session si le cookie de rafraîchissement est encore valide.
export default defineNuxtPlugin((nuxt) => {
  const { jeton, rafraichir } = useSession()
  nuxt.hook('app:suspense:resolve', () => {
    usePanier().restaurer()
    if (!jeton.value) void rafraichir()
  })
})
