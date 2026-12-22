/**
 * Le nom et la fonction écrits à l'accueil, repris sur la fiche de la tenue. Gardés le temps de la
 * visite, dans l'onglet seulement (sessionStorage) : jamais dans une adresse ni envoyés au service
 * avant la commande.
 */
const CLE = 'bibou-nom-brode'
export const NOM_MAX = 30
export const FONCTION_MAX = 28

interface NomBrode { nom: string, fonction: string }
const propre = (v: unknown, max: number) => (typeof v === 'string' ? v.replace(/\s+/g, ' ').trim().slice(0, max) : '')

export function useNomBrode() {
  const ecrit = useState<NomBrode>('nom-brode', () => ({ nom: '', fonction: '' }))

  function restaurer() {
    try {
      const garde = JSON.parse(sessionStorage.getItem(CLE) ?? 'null') as Partial<NomBrode> | null
      if (garde) ecrit.value = { nom: propre(garde.nom, NOM_MAX), fonction: propre(garde.fonction, FONCTION_MAX) }
    } catch { /* stockage indisponible : le nom vaut pour cette page */ }
  }

  function retenir() {
    try {
      sessionStorage.setItem(CLE, JSON.stringify(ecrit.value))
    } catch { /* de même */ }
  }

  /** « Aminata Traoré, sage-femme », ou vide sans nom : une fonction seule ne se brode pas d'office. */
  const texte = computed(() => {
    const nom = propre(ecrit.value.nom, NOM_MAX)
    const fonction = propre(ecrit.value.fonction, FONCTION_MAX)
    return nom && fonction ? `${nom}, ${fonction}` : nom
  })

  return { ecrit, texte, restaurer, retenir }
}
