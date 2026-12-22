// Les données de Telegram se lisent avant que le routeur démarre : il réécrit le « # » de
// l'adresse en le décodant, et leur signature ne serait plus lisible.
export default defineNuxtPlugin({
  name: 'telegram',
  enforce: 'pre',
  setup() {
    useInitData().value = lireInitData()
  },
})
