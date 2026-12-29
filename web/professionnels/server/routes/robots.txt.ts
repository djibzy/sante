/** Consignes aux moteurs de recherche : l'accueil et le catalogue des formations sont publics. */
export default defineEventHandler((event) => {
  setResponseHeader(event, 'Content-Type', 'text/plain; charset=utf-8')
  return ['User-agent: *', 'Allow: /$', 'Allow: /formations', 'Allow: /_nuxt/', 'Allow: /apercu.jpg', 'Disallow: /', ''].join('\n')
})
