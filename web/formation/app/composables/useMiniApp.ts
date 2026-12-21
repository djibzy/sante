/**
 * Mini-app Telegram : l'espace étudiants ouvert depuis le bot (commande /etudiants).
 *
 * Telegram ouvre https://formation.<domaine>/telegram avec, après « # », les données signées de
 * la personne (tgWebAppData). Elles sont gardées pour l'onglet, car la navigation fait
 * disparaître le « # ». Le script de Telegram n'est pas chargé : aucun script d'un autre site.
 */
const CLE = 'formation-telegram'

export const useInitData = () => useState('telegram-init-data', () => '')

/** Les données de Telegram, lues à l'ouverture ou gardées ; vides hors de Telegram. */
export function lireInitData(): string {
  const recues = new URLSearchParams(window.location.hash.slice(1)).get('tgWebAppData')
  try {
    if (recues) sessionStorage.setItem(CLE, recues)
    return recues ?? sessionStorage.getItem(CLE) ?? ''
  } catch {
    return recues ?? '' // stockage refusé : seulement pour cette page
  }
}
