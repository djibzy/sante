/**
 * Consignes aux moteurs de recherche : seule la présentation est publique. Les messageries et les réseaux lisent en plus
 * les pages qui se partagent, pour montrer l'aperçu du lien.
 */
const APERCUS = ['WhatsApp', 'facebookexternalhit', 'TelegramBot', 'LinkedInBot', 'Twitterbot'].map(nom => `User-agent: ${nom}`)
const PARTAGEES = ['/$', '/decouvrir', '/missions', '/evenements', '/rapports', '/apercu.jpg'].map(chemin => `Allow: ${chemin}`)

export default defineEventHandler((event) => {
  setResponseHeader(event, 'Content-Type', 'text/plain; charset=utf-8')
  return [...APERCUS, ...PARTAGEES, 'Disallow: /', '', 'User-agent: *', 'Allow: /$', 'Allow: /confidentialite', 'Disallow: /', ''].join('\n')
})
