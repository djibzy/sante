/**
 * « Voir comme » : isole l'onglet avant que le site démarre (useSimulation).
 *
 * - L'adresse porte toujours ?simulation=… : une page rechargée, ou ouverte dans un autre onglet,
 *   reste dans la simulation. Une page qui l'aurait perdu y revient.
 * - Ce que le site garde sur l'appareil (panier, brouillons, réponses hors ligne) va dans la mémoire
 *   de l'onglet : le vrai panier n'est ni lu ni changé.
 * - Un lien qui mènerait dehors est retenu (WhatsApp, téléphone, SMS) ou s'ouvre à part.
 */
const MESSAGERIES = /^(https?:\/\/(wa\.me|api\.whatsapp\.com|t\.me|telegram\.me)\/|(tel|sms|mailto|whatsapp|tg):)/i

export default defineNuxtPlugin({
  name: 'simulation',
  enforce: 'pre',
  setup(nuxtApp) {
    const outil = String((useRuntimeConfig().public as { outil?: string }).outil ?? '')
    if (!outil) return // ce site ne se simule pas encore
    const ici = new URL(location.href)
    const demande = ici.searchParams.get(PARAMETRE_SIMULATION) ?? ''
    let garde = ''
    try { garde = sessionStorage.getItem(PARAMETRE_SIMULATION) ?? '' } catch { /* stockage refusé */ }
    const personnage = demande || garde
    if (!personnage) return

    const { isoler, oublier, avertir } = useSimulation()
    if (personnage !== garde) oublier() // un autre personnage a son propre panier
    try { sessionStorage.setItem(PARAMETRE_SIMULATION, personnage) } catch { /* l'adresse suffit */ }
    // Isolé avant toute autre chose, même si la page va se recharger.
    isoler(outil, personnage)
    if (!demande) {
      ici.searchParams.set(PARAMETRE_SIMULATION, personnage)
      location.replace(ici)
      // Rien ne démarre d'ici là : une reprise de session coupée en route la ferait croire volée.
      return new Promise<void>(() => {})
    }

    try {
      const memoire = window.sessionStorage
      Object.defineProperty(window, 'localStorage', { configurable: true, get: () => memoire })
    } catch { /* stockage refusé : le site s'en passe déjà */ }

    const retenir = () => avertir('Simulation : aucun message ne part, aucun appel ne se lance.')
    const ouvrirFenetre = window.open.bind(window)
    window.open = (adresse, cible, options) => {
      if (MESSAGERIES.test(String(adresse ?? ''))) {
        retenir()
        return null
      }
      return ouvrirFenetre(adresse, cible, options)
    }
    if ('share' in navigator) {
      Object.defineProperty(navigator, 'share', { configurable: true, value: () => { retenir(); return Promise.resolve() } })
    }

    async function telecharger(url: URL) {
      const recue = await window.fetch(url)
      if (!recue.ok) return avertir('Ce fichier ne s\'ouvre pas dans la simulation.')
      const lien = document.createElement('a')
      lien.href = URL.createObjectURL(await recue.blob())
      lien.download = url.pathname.split('/').pop() || 'exemple'
      lien.click()
      setTimeout(() => URL.revokeObjectURL(lien.href), 60_000)
    }

    document.addEventListener('click', (evenement) => {
      const lien = evenement.target instanceof Element ? evenement.target.closest<HTMLAnchorElement>('a[href]') : null
      if (!lien || lien.closest('[data-hors-simulation]') || /^(blob|data):/.test(lien.href)) return
      if (MESSAGERIES.test(lien.href)) {
        evenement.preventDefault()
        evenement.stopPropagation()
        retenir()
        return
      }
      const url = new URL(lien.href)
      if (url.pathname.startsWith('/api/')) { // un PDF : il faut le jeton du personnage
        evenement.preventDefault()
        void telecharger(url)
      } else if (url.origin !== location.origin) {
        lien.target = '_blank'
        lien.rel = 'noopener'
        avertir('Ce lien s\'ouvre à part, dans le vrai site : il ne fait plus partie de la simulation.')
      } else if (lien.target === '_blank' && !url.searchParams.has(PARAMETRE_SIMULATION)) {
        url.searchParams.set(PARAMETRE_SIMULATION, personnage)
        lien.href = url.href
      }
    }, true)

    nuxtApp.hook('app:created', () => {
      useRouter().beforeEach((vers) => {
        if (vers.query[PARAMETRE_SIMULATION] === personnage) return
        return { path: vers.path, hash: vers.hash, query: { ...vers.query, [PARAMETRE_SIMULATION]: personnage } }
      })
    })
  },
})
