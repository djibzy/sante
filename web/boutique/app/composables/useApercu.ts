/**
 * Mode aperçu du propriétaire : le catalogue d'essai s'ajoute aux vrais produits, sur ce seul
 * appareil. Le choix vit dans un cookie lisible par le rendu serveur, qui laisse alors le
 * navigateur charger le catalogue avec la session (le serveur Nuxt ne la connaît pas).
 *
 * L'API ne tient compte de « ?apercu=1 » que pour le propriétaire : pour tout autre visiteur,
 * même avec ce cookie, la boutique reste celle du public.
 */
export function useApercu() {
  // Valeur brute « 1 », sans le JSON de useCookie : le serveur la lit telle quelle.
  const cookie = useCookie<string | null>('bibou_apercu', {
    sameSite: 'lax', maxAge: 60 * 60 * 24 * 30, default: () => null,
    encode: valeur => valeur ?? '', decode: valeur => valeur ?? null,
  })
  // « Voir comme » a ses propres articles : l'aperçu du vrai compte n'y entre pas.
  const { etat: simulation } = useSimulation()
  const demande = computed(() => cookie.value === '1' && !simulation.value)
  const { aLeRole } = useSession()
  // Bandeau et commande simulée : seulement pour une personne de la gestion connectée.
  const actif = computed(() => demande.value && aLeRole('boutique:admin'))
  /** Paramètres à ajouter aux appels du catalogue et du panier. */
  const requete = computed(() => (demande.value ? { apercu: '1' } : {}) as Record<string, string>)

  function activer() {
    cookie.value = '1'
  }
  function quitter() {
    cookie.value = null
  }
  return { demande, actif, requete, activer, quitter }
}
