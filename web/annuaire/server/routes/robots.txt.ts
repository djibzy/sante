/** Consignes aux moteurs de recherche : l'annuaire est public, l'espace de l'équipe non. */
export default defineEventHandler((event) => {
  setResponseHeader(event, 'Content-Type', 'text/plain; charset=utf-8')
  return ['User-agent: *', 'Disallow: /equipe', 'Allow: /', ''].join('\n')
})
