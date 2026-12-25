// Les réponses données sans réseau partent dès qu'il revient, quelle que soit la page ouverte.
export default defineNuxtPlugin(() => {
  const { enLigne, relire, envoyer } = useHorsLigne()
  onNuxtReady(() => {
    relire()
    enLigne.value = navigator.onLine
    if (navigator.onLine) void envoyer()
    window.addEventListener('online', () => {
      enLigne.value = true
      void envoyer()
    })
    window.addEventListener('offline', () => { enLigne.value = false })
  })
})
