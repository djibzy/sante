/**
 * Articles vus récemment, gardés sur l'appareil (sans compte) : le client retrouve la blouse
 * regardée la veille sans la rechercher. Douze au plus, le plus récent d'abord.
 */
const CLE = 'bibou-vus'
const MAX = 12

export function useVusRecemment() {
  const slugs = useState<string[]>('vus-recemment', () => [])

  function restaurer() {
    try {
      const brut = localStorage.getItem(CLE)
      slugs.value = brut ? (JSON.parse(brut) as string[]).filter(s => typeof s === 'string').slice(0, MAX) : []
    } catch {
      slugs.value = []
    }
  }

  function retenir(slug: string) {
    restaurer()
    slugs.value = [slug, ...slugs.value.filter(s => s !== slug)].slice(0, MAX)
    try {
      localStorage.setItem(CLE, JSON.stringify(slugs.value))
    } catch {
      // Stockage indisponible : la liste vaut pour cette visite.
    }
  }

  function oublier() {
    slugs.value = []
    try { localStorage.removeItem(CLE) } catch { /* rien */ }
  }

  return { slugs, restaurer, retenir, oublier }
}
