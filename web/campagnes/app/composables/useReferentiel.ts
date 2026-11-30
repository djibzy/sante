import type { Referentiel } from '~/types/campagnes'

/** Les listes fermées du service (réseaux, formats, compteurs…), lues une fois par visite. */
export function useReferentiel() {
  const { appeler } = useApiCampagnes()
  const referentiel = useState<Referentiel | null>('referentiel', () => null)
  async function chargerReferentiel() {
    referentiel.value ??= await appeler<Referentiel>('/api/v1/referentiel')
    return referentiel.value
  }
  return { referentiel, chargerReferentiel }
}
