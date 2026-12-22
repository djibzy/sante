/** Adresses des espaces de Yasal Santé et des contacts, d'après les réglages du serveur. */
export function useEspaces() {
  const c = useRuntimeConfig().public
  const vers = (site: string) => (chemin = '/') => `${site}${chemin}`
  const numero = String(c.whatsapp || '').replace(/\D/g, '')
  const bot = String(c.telegramBot || '').replace(/^@/, '')
  const campagnes = vers(c.siteCampagnes)
  return {
    boutique: vers(c.siteBoutique),
    prestations: vers(c.sitePrestations),
    campagnes,
    formation: vers(c.siteFormation),
    telegram: bot ? `https://t.me/${bot}` : '',
    // Une ONG préfère parler à quelqu'un ; sans numéro, la présentation de Campagnes.
    parlerCampagne: numero
      ? `https://wa.me/${numero}?text=${encodeURIComponent('Bonjour Yasal Santé, je prépare une campagne de sensibilisation.')}`
      : campagnes(),
  }
}
