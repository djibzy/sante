/**
 * Fermeture de la session après 15 minutes sans activité, pour les rôles qui voient l'annuaire
 * et les missions de tous : propriétaire, direction, responsable des bénévoles. Un bénévole ou
 * un partenaire ne voit que ses propres écrans : sa session reste ouverte.
 *
 * Ce que ce verrou protège : un poste ou un téléphone laissé ouvert, repris par quelqu'un
 * d'autre. Il agit dans le navigateur ; il ne remplace ni le mot de passe ni le second code.
 *
 * - L'activité, c'est un appui, une frappe ou un défilement. Elle est partagée entre les onglets
 *   (un horodatage dans le stockage du navigateur) : travailler dans un onglet garde les autres
 *   ouverts.
 * - Le délai se vérifie à chaque geste, toutes les 30 secondes et au retour sur l'onglet : au
 *   réveil d'un ordinateur, le premier clic ferme la session au lieu de la prolonger.
 * - À l'ouverture d'une page, une session reprise après plus de 15 minutes est fermée aussi :
 *   fermer le navigateur ne contourne pas le délai.
 * - La session est fermée sur le serveur (le jeton de rafraîchissement est révoqué) : les autres
 *   onglets se ferment à leur tour. Une saisie du cadrage en cours se retrouve au retour
 *   (voir useBrouillons).
 */
export const DELAI_INACTIVITE = 15 * 60_000
const CLE = 'campagnes.derniere-activite'
const GESTES = ['pointerdown', 'keydown', 'scroll', 'touchstart'] as const

function lire(): number {
  try {
    return Number(localStorage.getItem(CLE)) || 0
  } catch {
    return 0 // stockage refusé (navigation privée stricte) : la mémoire de l'onglet suffit
  }
}

function ecrire(instant: number) {
  try {
    localStorage.setItem(CLE, String(instant))
  } catch {
    // voir lire()
  }
}

export default defineNuxtPlugin(() => {
  const { moi, charger } = useMoi()
  const { utilisateur, fermer: fermerIci, deconnexion } = useSession()
  const router = useRouter()

  // La dernière activité connue avant cette ouverture de page, tous onglets confondus.
  const avant = lire()
  let dernier = Date.now()
  let ecrit = 0
  let fermeture = false
  let demarre = false

  const concerne = () => !!moi.value?.role && COORDINATION.includes(moi.value.role)
  const expire = (depuis: number) => Date.now() - depuis >= DELAI_INACTIVITE

  async function fermer() {
    if (fermeture) return
    fermeture = true
    const retour = router.currentRoute.value.fullPath
    try {
      // D'abord l'écran : plus rien de la session ne reste affiché pendant l'appel au serveur.
      fermerIci()
      moi.value = null
      await navigateTo({ path: '/connexion', query: { motif: 'inactivite', retour } })
      await deconnexion()
    } catch {
      // Hors ligne : la session est fermée ici ; au prochain chargement, elle le sera encore
      // (l'horodatage gardé est ancien), puis sur le serveur.
    } finally {
      fermeture = false
    }
  }

  function verifier() {
    if (concerne() && expire(Math.max(dernier, lire()))) void fermer()
  }

  function geste() {
    const maintenant = Date.now()
    if (maintenant - dernier < 1000) return
    // Un geste après le délai ne prolonge rien : il ferme.
    if (concerne() && expire(Math.max(dernier, lire()))) {
      void fermer()
      return
    }
    dernier = maintenant
    // Sans session (page de connexion), rien ne s'écrit : l'horodatage gardé reste celui de la
    // dernière activité d'une personne connectée.
    if (utilisateur.value && maintenant - ecrit > 10_000) {
      ecrit = maintenant
      ecrire(maintenant)
    }
  }

  // Se connecter est une activité : l'horodatage gardé repart de là. Une session seulement
  // reprise au chargement de la page, elle, n'y touche pas : c'est lui qui la juge.
  watch(() => utilisateur.value?.id, (compte) => {
    if (!compte || !demarre) return
    dernier = ecrit = Date.now()
    ecrire(dernier)
  })

  onNuxtReady(async () => {
    await charger() // la session reprise au chargement et mon rôle
    if (utilisateur.value && concerne() && avant && expire(avant)) await fermer()
    demarre = true
    for (const type of GESTES) window.addEventListener(type, geste, { capture: true, passive: true })
    document.addEventListener('visibilitychange', () => {
      if (!document.hidden) verifier()
    })
    window.addEventListener('pageshow', verifier)
    window.setInterval(verifier, 30_000)
  })
})
