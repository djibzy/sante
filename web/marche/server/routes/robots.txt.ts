/** Consignes aux moteurs de recherche : le catalogue est public, le reste non. */
export default defineEventHandler((event) => {
  setResponseHeader(event, 'Content-Type', 'text/plain; charset=utf-8')
  return [
    'User-agent: *',
    ...['/panier', '/suivi', '/commandes', '/compte', '/vendeur', '/equipe', '/telegram', '/connexion', '/inscription', '/mot-de-passe-oublie']
      .map(chemin => `Disallow: ${chemin}`),
    '',
  ].join('\n')
})
