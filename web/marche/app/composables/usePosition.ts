import type { Boutique } from '~/types/marche'

interface Point { latitude: number, longitude: number }

/**
 * Position de la personne, seulement si elle la demande. Elle reste dans la page : la distance se
 * calcule ici, rien n'est envoyé ni gardé.
 */
export function usePosition() {
  const position = useState<Point | null>('position', () => null)
  const erreur = useState('position-erreur', () => '')
  const recherche = useState('position-recherche', () => false)

  function demander() {
    erreur.value = ''
    if (!navigator.geolocation) {
      erreur.value = 'Ce téléphone ne donne pas sa position.'
      return
    }
    recherche.value = true
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        position.value = { latitude: coords.latitude, longitude: coords.longitude }
        recherche.value = false
      },
      () => {
        erreur.value = 'Position introuvable. Autorisez-la dans votre téléphone, puis réessayez.'
        recherche.value = false
      },
      { maximumAge: 300_000, timeout: 15_000 },
    )
  }

  /** En kilomètres, à vol d'oiseau ; null si l'un des deux points manque. */
  function distance(boutique: Pick<Boutique, 'latitude' | 'longitude'>): number | null {
    const ici = position.value
    if (!ici || boutique.latitude === null || boutique.longitude === null) return null
    const rad = Math.PI / 180
    const x = (boutique.longitude - ici.longitude) * rad * Math.cos(((boutique.latitude + ici.latitude) / 2) * rad)
    const y = (boutique.latitude - ici.latitude) * rad
    return Math.hypot(x, y) * 6371
  }

  /** « À 0,8 km, livré en 25 min », ou le quartier quand la distance n'est pas connue. */
  function resume(boutique: Boutique): string {
    const km = distance(boutique)
    const lieu = km === null
      ? boutique.quartier
      : `À ${km.toLocaleString('fr-FR', { maximumFractionDigits: km < 10 ? 1 : 0 })} km`
    if (!boutique.livre) return `${lieu}, retrait en boutique`
    return boutique.delai_livraison ? `${lieu}, livré en ${boutique.delai_livraison}` : `${lieu}, livraison possible`
  }

  const parDistance = <T>(liste: T[], boutique: (x: T) => Boutique): T[] =>
    [...liste].sort((a, b) => (distance(boutique(a)) ?? Infinity) - (distance(boutique(b)) ?? Infinity) || 0)

  return { position, erreur, recherche, demander, distance, resume, parDistance }
}
