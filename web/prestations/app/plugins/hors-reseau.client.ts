// Les saisies gardées sur le téléphone partent au retour du réseau (voir useHorsReseau).
export default defineNuxtPlugin(() => {
  const { saisies, reprendre, restaurer } = useHorsReseau()
  onNuxtReady(() => {
    restaurer()
    const essayer = () => {
      if (saisies.value.length && navigator.onLine) void reprendre()
    }
    window.addEventListener('online', essayer)
    // Un réseau faible revient sans que le navigateur le dise.
    setInterval(essayer, 30_000)
    watch(() => saisies.value.length, essayer)
  })
})
