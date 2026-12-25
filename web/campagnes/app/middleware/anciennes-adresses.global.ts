// Les adresses d'avant (messages déjà envoyés, favoris) mènent à l'écran qui les remplace : le
// bénévole a trois pages, une campagne a cinq espaces. Les autres paramètres suivent.
export default defineNuxtRouteMiddleware((to) => {
  const chemin = to.path.replace(/\/+$/, '').toLowerCase()
  const vers = (path: string, query = {}) => navigateTo({ path, query: { ...to.query, ...query }, hash: to.hash }, { replace: true })
  if (chemin === '/benevole/digital') return vers('/benevole/aujourdhui')
  if (chemin === '/benevole/signalement') return vers('/benevole', { voir: 'signalement' })

  const [, brute, page = ''] = /^\/campagnes\/(ca-\d+)(?:\/([^/]+))?$/.exec(chemin) ?? []
  if (!brute) return
  const reference = brute.toUpperCase()
  // Une rubrique rangée ailleurs depuis (`/preparation?voir=textes`) s'ouvre dans son espace.
  const voir = to.query.voir
  if (voir === 'moyens') return navigateTo(adressePage(reference, 'budget'), { replace: true })
  if (estRubrique(voir)) return RUBRIQUES[voir].page === page ? undefined : vers(adressePage(reference, RUBRIQUES[voir].page))
  const nouvelle = Object.hasOwn(ANCIENNES_PAGES, page) ? ANCIENNES_PAGES[page] : undefined
  if (!nouvelle) return
  if ('page' in nouvelle) return vers(adressePage(reference, nouvelle.page))
  return vers(adressePage(reference, RUBRIQUES[nouvelle.rubrique].page), { voir: nouvelle.rubrique })
})
