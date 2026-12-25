import type { Centre } from '~/types/annuaire'

/**
 * Position de la personne, seulement si elle la demande. La distance se calcule dans la page : la
 * position n'est ni envoyée, ni gardée.
 */
export function usePosition() {
  const position = useState<{ latitude: number, longitude: number } | null>('position', () => null)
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
  function distance(centre: Pick<Centre, 'latitude' | 'longitude'>): number | null {
    const ici = position.value
    if (!ici || centre.latitude === null || centre.longitude === null) return null
    const rad = Math.PI / 180
    const x = (centre.longitude - ici.longitude) * rad * Math.cos(((centre.latitude + ici.latitude) / 2) * rad)
    const y = (centre.latitude - ici.latitude) * rad
    return Math.hypot(x, y) * 6371
  }

  /** Un centre sans position connue vient après les autres, dans l'ordre alphabétique reçu. */
  const parDistance = (liste: Centre[]) =>
    liste
      .map(centre => ({ centre, km: distance(centre) ?? Number.MAX_VALUE }))
      .sort((a, b) => a.km - b.km)
      .map(x => x.centre)

  return { position, erreur, recherche, demander, oublier: () => { position.value = null }, distance, parDistance }
}

export function nomDistance(km: number): string {
  if (km < 1) return `À ${Math.max(50, Math.round(km * 20) * 50)} m.`
  return `À ${km.toLocaleString('fr-FR', { maximumFractionDigits: km < 10 ? 1 : 0 })} km.`
}
