/**
 * Favoris gardés sur l'appareil, sans compte. Avec un compte, ils suivent la personne : ceux de
 * l'appareil s'ajoutent aux siens à la connexion, puis chaque changement est enregistré.
 */
const CLE = 'bibou-favoris'
const CLE_COMPTE = 'bibou-favoris-compte' // compte dont cet appareil a déjà repris les favoris
const FAVORIS_MAX = 50

function lire(cle: string): string | null {
  try {
    return localStorage.getItem(cle)
  } catch {
    return null
  }
}
function ecrire(cle: string, valeur: string | null) {
  try {
    if (valeur === null) localStorage.removeItem(cle)
    else localStorage.setItem(cle, valeur)
  } catch {
    // Stockage indisponible : les favoris restent le temps de la visite.
  }
}

export function useFavoris() {
  const slugs = useState<string[]>('favoris', () => [])
  const nombre = computed(() => slugs.value.length)
  const { utilisateur } = useSession()
  const { appeler } = useApiBoutique()

  function garder(liste: string[]) {
    slugs.value = liste.slice(0, FAVORIS_MAX)
    ecrire(CLE, JSON.stringify(slugs.value))
  }

  function restaurer() {
    try {
      slugs.value = (JSON.parse(lire(CLE) ?? '[]') as string[]).slice(0, FAVORIS_MAX)
    } catch {
      slugs.value = []
    }
  }

  async function envoyer() {
    const compte = utilisateur.value?.id
    if (!compte) return
    try {
      await appeler('/api/v1/mes-favoris', { method: 'PUT', body: { slugs: slugs.value } })
      ecrire(CLE_COMPTE, compte)
    } catch {
      ecrire(CLE_COMPTE, null) // pas enregistré : la prochaine visite réunira les deux listes
    }
  }

  /** À la connexion. Un appareil déjà à jour prend la liste du compte : un favori retiré ailleurs
   * ne revient pas. */
  async function reprendreDuCompte() {
    const compte = utilisateur.value?.id
    if (!compte) return
    try {
      const { slugs: siens } = await appeler<{ slugs: string[] }>('/api/v1/mes-favoris')
      if (lire(CLE_COMPTE) === compte) {
        garder(siens)
        return
      }
      const reunis = [...new Set([...slugs.value, ...siens])]
      garder(reunis)
      if (reunis.length !== siens.length) await envoyer()
      else ecrire(CLE_COMPTE, compte)
    } catch {
      // hors ligne : ceux de l'appareil suffisent
    }
  }

  /** Déconnexion : sur un téléphone partagé, les favoris du compte ne restent pas. */
  function oublierLeCompte() {
    if (!lire(CLE_COMPTE)) return
    garder([])
    ecrire(CLE_COMPTE, null)
  }

  function basculer(slug: string) {
    garder(slugs.value.includes(slug) ? slugs.value.filter(s => s !== slug) : [slug, ...slugs.value])
    void envoyer()
  }

  return { slugs, nombre, restaurer, basculer, reprendreDuCompte, oublierLeCompte, estFavori: (slug: string) => slugs.value.includes(slug) }
}
