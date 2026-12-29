/** Un geste à la fois : bouton en attente, erreur lisible. */
export function useAction() {
  const attente = ref(false)
  const erreur = ref('')
  async function agir(faire: () => Promise<unknown>) {
    erreur.value = ''
    attente.value = true
    try {
      await faire()
    } catch (e) {
      erreur.value = messageErreur(e)
    } finally {
      attente.value = false
    }
  }
  return { attente, erreur, agir }
}
