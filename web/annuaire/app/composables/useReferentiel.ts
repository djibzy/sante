import type { Choix, Referentiel } from '~/types/annuaire'

/** Types, communes et services, lus une fois par visite, et leurs noms. */
export async function useReferentiel() {
  const { appeler } = useApiAnnuaire()
  const { data, error, refresh } = await useAsyncData('referentiel', () => appeler<Referentiel>('/api/v1/referentiel'))
  const nom = (liste: Choix[] | undefined, code: string) => liste?.find(c => c.code === code)?.nom ?? code
  return {
    referentiel: data,
    panne: error,
    relire: refresh,
    nomType: (code: string) => nom(data.value?.types, code),
    nomCommune: (code: string) => nom(data.value?.communes, code),
    nomService: (code: string) => nom(data.value?.services, code),
  }
}
