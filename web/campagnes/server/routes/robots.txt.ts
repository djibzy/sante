/** Consignes aux moteurs de recherche : seule la présentation est publique. */
export default defineEventHandler((event) => {
  setResponseHeader(event, 'Content-Type', 'text/plain; charset=utf-8')
  return ['User-agent: *', 'Allow: /$', 'Allow: /confidentialite', 'Disallow: /', ''].join('\n')
})
