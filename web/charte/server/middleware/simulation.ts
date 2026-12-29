/**
 * « Voir comme » (?simulation=…) : la page se construit entièrement dans le navigateur, avec les
 * exemples de la simulation. Le serveur, lui, n'aurait que les vraies données à y mettre.
 */
export default defineEventHandler((event) => {
  if (!getQuery(event).simulation) return
  event.context.nuxt = { ...event.context.nuxt, noSSR: true }
  setResponseHeader(event, 'X-Robots-Tag', 'noindex')
  setResponseHeader(event, 'Cache-Control', 'no-store')
})
