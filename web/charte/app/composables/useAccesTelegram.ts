/**
 * Créer son compte, ou choisir un nouveau mot de passe, avec un code reçu dans Telegram.
 *
 * Le site donne un numéro et reçoit une « demande » ; le bot vérifie que ce numéro est bien celui
 * de la personne et lui donne un code ; la page renvoie les deux. La demande est gardée pour
 * l'onglet : sur un téléphone, passer par Telegram recharge souvent la page au retour.
 */
export interface DemandeAcces {
  demande: string
  telephone: string
  lien: string
  bot: string
  minutes: number
}
export interface CodeVerifie { nouveau: boolean, nom: string | null, longueur_min: number }
export interface MotDePasseAcces { mot_de_passe: string, nom?: string, accepte_conditions?: boolean, second_facteur?: string }

const CLE = 'yasal-acces-telegram'
const RACINE = '/api/v1/auth/telegram/acces'

export function useAccesTelegram() {
  const { appelerComptes, ouvrir } = useSession()
  const demande = useState<DemandeAcces | null>('acces-telegram', () => null)

  function garder(nouvelle: DemandeAcces | null) {
    demande.value = nouvelle
    try {
      if (nouvelle) sessionStorage.setItem(CLE, JSON.stringify({ ...nouvelle, fin: Date.now() + nouvelle.minutes * 60_000 }))
      else sessionStorage.removeItem(CLE)
    } catch { /* stockage refusé : seulement pour cette page */ }
  }

  /** La demande laissée par cet onglet, si elle peut encore servir. */
  function retrouver() {
    if (demande.value) return
    try {
      const { fin, ...gardee } = JSON.parse(sessionStorage.getItem(CLE) ?? '{}') as DemandeAcces & { fin?: number }
      if (fin && fin > Date.now()) demande.value = gardee
      else sessionStorage.removeItem(CLE)
    } catch { /* rien de gardé */ }
  }

  async function disponible(): Promise<boolean> {
    try {
      return (await appelerComptes<{ disponible: boolean }>(RACINE, undefined, 'GET')).disponible
    } catch {
      return false
    }
  }

  async function demander(telephone: string, initData = '', espace = '') {
    garder(await appelerComptes<DemandeAcces>(RACINE, {
      telephone, ...(initData ? { init_data: initData, espace: espace || undefined } : {}),
    }))
  }

  /** Mini-app rouverte après avoir reçu le code : vrai si une demande attendait. */
  async function reprendre(initData: string): Promise<boolean> {
    try {
      const trouvee = await appelerComptes<DemandeAcces | null>(`${RACINE}/reprise`, { init_data: initData })
      if (trouvee) garder(trouvee)
      return !!trouvee
    } catch {
      return false
    }
  }

  const verifierCode = (code: string) =>
    appelerComptes<CodeVerifie>(`${RACINE}/code`, { demande: demande.value?.demande, code })

  /** Le compte est créé, ou son mot de passe changé ; la personne est connectée. */
  async function choisirMotDePasse(code: string, donnees: MotDePasseAcces) {
    ouvrir(await appelerComptes(`${RACINE}/mot-de-passe`, { demande: demande.value?.demande, code, ...donnees }))
    garder(null)
  }

  return { demande, garder, retrouver, disponible, demander, reprendre, verifierCode, choisirMotDePasse }
}
