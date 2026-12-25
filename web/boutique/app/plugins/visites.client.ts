// Compte les pages ouvertes et celles où les visites s'arrêtent, sans suivre personne : aucun
// cookie, aucun identifiant, rien que le nom de la page. Les étapes de l'achat ne comptent qu'une
// fois par visite ; l'onglet s'en souvient, pas le serveur. L'équipe et l'aperçu ne comptent pas.
export default defineNuxtPlugin(() => {
  const base = useRuntimeConfig().public.apiBoutique
  const router = useRouter()
  const { attendre, aLeRole } = useSession()
  const { demande: apercu } = useApercu()
  const { nombre } = usePanier()
  const CLE = 'bibou-etapes'
  let courante: string | null = null

  const horsCompte = () => apercu.value || navigator.doNotTrack === '1' || /bot|crawl|spider/i.test(navigator.userAgent)
    || ['boutique:admin', 'boutique:atelier', 'boutique:partenaire'].some(aLeRole)
  function envoyer(page: string, nature: 'vue' | 'sortie' = 'vue') {
    if (!navigator.onLine || horsCompte()) return
    void fetch(`${base}/api/v1/visites?page=${encodeURIComponent(page)}&nature=${nature}`, {
      method: 'POST', credentials: 'omit', keepalive: true,
    }).catch(() => { /* une visite de moins dans le compte, rien de grave */ })
  }
  function etape(nom: 'visite' | 'fiche' | 'panier' | 'commande' | 'envoyee') {
    try {
      const faites = JSON.parse(sessionStorage.getItem(CLE) ?? '[]') as string[]
      if (faites.includes(nom)) return
      sessionStorage.setItem(CLE, JSON.stringify([...faites, nom]))
    } catch {
      return // sans mémoire d'onglet, chaque page compterait pour une visite
    }
    envoyer(`etape:${nom}`)
  }
  function ouvrir(chemin: string, nouvelle: boolean) {
    courante = pageComptee(chemin)
    if (!courante) return
    etape('visite')
    envoyer(courante)
    if (courante.startsWith('produit:')) etape('fiche')
    if (courante === 'commande') etape('commande')
    if (courante === 'suivi' && nouvelle) etape('envoyee')
  }

  onNuxtReady(async () => {
    await attendre() // savoir d'abord si c'est l'équipe
    const ici = router.currentRoute.value
    ouvrir(ici.path, ici.query.nouvelle === '1')
    router.afterEach((vers, depuis) => { if (vers.path !== depuis.path) ouvrir(vers.path, vers.query.nouvelle === '1') })
    watch(nombre, (apres, avant) => { if (apres > avant && courante) etape('panier') })
    window.addEventListener('pagehide', () => { if (courante) envoyer(courante, 'sortie') })
  })
})
