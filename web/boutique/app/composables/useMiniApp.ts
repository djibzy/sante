/**
 * Mini-app Telegram de Bibou : la boutique ouverte depuis le bot, pour la vente seulement.
 *
 * Telegram ouvre https://boutique.<domaine>/telegram avec, après « # », les données signées de la
 * personne (tgWebAppData). Elles sont gardées pour l'onglet (sessionStorage) : la navigation dans
 * la boutique fait disparaître le « # ». Le script de Telegram n'est pas chargé : la boutique
 * garde sa politique de sécurité (aucun script d'un autre site).
 */
const CLE = 'bibou-telegram'

export function useMiniApp() {
  const initData = useState('telegram-init-data', () => '')
  return { initData, actif: computed(() => !!initData.value) }
}

let lues: string | undefined

/** Les données de Telegram, lues à l'ouverture (dans le « # » de l'adresse) ou gardées. L'adresse
 * n'est lue qu'une fois, avant le routeur (voir plugins/telegram.client) : il la réécrit ensuite. */
export function lireInitData(): string {
  lues ??= lireAdresse()
  return lues
}

function lireAdresse(): string {
  const recues = new URLSearchParams(window.location.hash.slice(1)).get('tgWebAppData')
  try {
    if (recues) sessionStorage.setItem(CLE, recues)
    return recues ?? sessionStorage.getItem(CLE) ?? ''
  } catch {
    return recues ?? '' // stockage refusé : seulement pour cette page
  }
}

/** Pages de l'équipe : jamais dans la mini-app, qui ne sert qu'à vendre. */
export const PAGES_EQUIPE = ['/gestion', '/atelier', '/partenaire', '/commande-equipe']
