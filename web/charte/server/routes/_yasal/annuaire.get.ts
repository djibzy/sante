/**
 * L'annuaire a-t-il assez de centres pour qu'on y envoie du monde ? Il le dit lui-même ; la réponse
 * est gardée dix minutes. S'il ne répond pas, la dernière réponse connue vaut encore, et la page
 * n'attend jamais plus de deux secondes.
 */
let ouvert = false
let relireApres = 0

export default defineEventHandler(async (event) => {
  const adresse = String(useRuntimeConfig(event).annuaireInterne || '')
  if (adresse && Date.now() >= relireApres) {
    relireApres = Date.now() + 60_000 // en panne : on réessaie dans une minute
    try {
      const vue = await $fetch<{ ouvert: boolean }>('/api/v1/referentiel', { baseURL: adresse, timeout: 2000, retry: 0 })
      ouvert = vue.ouvert === true
      relireApres = Date.now() + 600_000
    } catch {
      console.warn('L\'annuaire ne répond pas')
    }
  }
  return { ouvert }
})
