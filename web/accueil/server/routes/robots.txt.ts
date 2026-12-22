/** Consignes aux moteurs de recherche : la page d'accueil est publique. */
export default defineEventHandler((event) => {
  setResponseHeader(event, 'Content-Type', 'text/plain; charset=utf-8')
  return ['User-agent: *', 'Allow: /', ''].join('\n')
})
