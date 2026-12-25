// Les adresses d'avant (messages déjà envoyés, favoris) mènent à l'écran qui les remplace : le
// bénévole a trois pages, une campagne en a cinq. Les autres paramètres suivent.
export default defineNuxtRouteMiddleware((to) => {
  const chemin = to.path.replace(/\/+$/, '').toLowerCase()
  const vers = (path: string, query = {}) => navigateTo({ path, query: { ...to.query, ...query }, hash: to.hash }, { replace: true })
  if (chemin === '/benevole/digital') return vers('/benevole/aujourdhui')
  if (chemin === '/benevole/signalement') return vers('/benevole', { voir: 'signalement' })

  const [, reference, ancienne] = /^\/campagnes\/([^/]+)\/([^/]+)$/.exec(chemin) ?? []
  const nouvelle = ancienne && Object.hasOwn(ANCIENNES_PAGES, ancienne) ? ANCIENNES_PAGES[ancienne] : undefined
  if (!reference || !nouvelle) return
  if ('page' in nouvelle) return vers(adressePage(reference.toUpperCase(), nouvelle.page))
  const { path, query } = adresseRubrique(reference.toUpperCase(), nouvelle.rubrique)
  return vers(path, query)
})
