/** Consignes aux moteurs de recherche : seul l'accueil est public. */
export default defineEventHandler((event) => {
  setResponseHeader(event, 'Content-Type', 'text/plain; charset=utf-8')
  return ['User-agent: *', 'Allow: /$', 'Disallow: /', ''].join('\n')
})
