/** Adresses des espaces de Yasal Santé et des contacts, d'après les réglages du serveur. */
export function useEspaces() {
  const c = useRuntimeConfig().public
  const vers = (site: string) => (chemin = '/') => `${site}${chemin}`
  const numero = String(c.whatsapp || '').replace(/\D/g, '')
  const bot = String(c.telegramBot || '').replace(/^@/, '')
  const boutique = vers(c.siteBoutique)
  const campagnes = vers(c.siteCampagnes)
  // Sans numéro WhatsApp, la page qui répond le mieux à la demande.
  const ecrire = (message: string, repli: string) => (numero ? `https://wa.me/${numero}?text=${encodeURIComponent(message)}` : repli)
  return {
    boutique,
    prestations: vers(c.sitePrestations),
    campagnes,
    formation: vers(c.siteFormation),
    annuaire: vers(c.siteAnnuaire),
    telegram: bot ? `https://t.me/${bot}` : '',
    parlerCampagne: ecrire('Bonjour Yasal Santé, je prépare une campagne de sensibilisation.', campagnes()),
    inscrireCentre: ecrire('Bonjour Yasal Santé, je veux inscrire mon centre de santé dans l\'annuaire.', boutique('/contact')),
  }
}
