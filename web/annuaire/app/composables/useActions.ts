/** Charger un écran puis y agir : une action, le rechargement, et un message ou une erreur. */
export function useActions(charger: () => Promise<void>) {
  const erreur = ref('')
  const message = ref('')
  const envoi = ref(false)
  const charge = ref(false)

  /** Vrai si tout a réussi. L'action peut rendre la phrase à montrer. */
  async function agir(action: () => Promise<string | void>): Promise<boolean> {
    erreur.value = message.value = ''
    envoi.value = true
    try {
      const suite = await action()
      await charger()
      charge.value = true
      message.value = suite ?? ''
      return true
    } catch (e) {
      erreur.value = messageErreur(e)
      return false
    } finally {
      envoi.value = false
    }
  }
  const ouvrir = () => agir(async () => {})
  return { erreur, message, envoi, charge, agir, ouvrir }
}
