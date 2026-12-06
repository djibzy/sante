/**
 * Les logos des campagnes, lus par l'API (jamais par une adresse publique) puis gardés le temps
 * de la visite : une adresse « blob: » par campagne, partagée par tous les écrans.
 */
const enCours = new Map<string, Promise<string>>()

export function useLogos() {
  const logos = useState<Record<string, string>>('logos-campagnes', () => ({}))
  const { appeler } = useApiCampagnes()

  /** L'adresse locale du logo ; vide s'il ne se lit pas (le nom de la campagne le remplace). */
  async function logo(reference: string, version = ''): Promise<string> {
    const cle = `${reference.toUpperCase()}:${version}`
    if (logos.value[cle]) return logos.value[cle]!
    if (!enCours.has(cle)) {
      enCours.set(cle, appeler<Blob>(`/api/v1/campagnes/${reference}/logo`, { responseType: 'blob' })
        .then((image) => {
          const adresse = URL.createObjectURL(image)
          logos.value = { ...logos.value, [cle]: adresse }
          return adresse
        })
        .catch(() => '')
        .finally(() => enCours.delete(cle)))
    }
    return await enCours.get(cle)!
  }

  return { logo }
}
