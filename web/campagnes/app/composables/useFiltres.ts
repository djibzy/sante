/** Un filtre du catalogue : ses choix, et ce que chaque fiche y répond. */
export interface Filtre<T> { cle: string; titre: string; valeurs: (x: T) => { cle: string; nom: string }[]; ordre?: string[] }
export interface GroupeFiltre { cle: string; titre: string; choix: { cle: string; nom: string; n: number }[] }

/**
 * Filtrer une liste comme un catalogue de cours : des cases par groupe, le nombre de réponses à
 * côté de chacune. Deux cases d'un même groupe s'ajoutent, deux groupes se croisent. Les choix sont
 * dans l'adresse de la page : on peut l'envoyer, et « retour » les retrouve.
 */
export function useFiltres<T>(liste: () => T[], filtres: Filtre<T>[], textes: (x: T) => string[]) {
  const route = useRoute()
  const routeur = useRouter()
  const lire = (cle: string) => String(route.query[cle] ?? '').split(',').filter(Boolean)
  const choisis = reactive<Record<string, string[]>>(Object.fromEntries(filtres.map(f => [f.cle, lire(f.cle)])))
  const recherche = ref(String(route.query.q ?? ''))

  const convient = (x: T, f: Filtre<T>) => !choisis[f.cle]!.length || f.valeurs(x).some(v => choisis[f.cle]!.includes(v.cle))
  const cherches = computed(() => liste().filter(x => !recherche.value.trim() || contientLesMots(recherche.value.trim(), ...textes(x))))
  const trouves = computed(() => cherches.value.filter(x => filtres.every(f => convient(x, f))))

  const groupes = computed<GroupeFiltre[]>(() => filtres.map((f) => {
    // Le compte d'une case suppose les autres groupes tels qu'ils sont.
    const reste = cherches.value.filter(x => filtres.every(g => g === f || convient(x, g)))
    const choix = new Map<string, { cle: string; nom: string; n: number }>()
    for (const x of liste()) for (const v of f.valeurs(x)) if (v.cle) choix.set(v.cle, { ...v, n: 0 })
    for (const x of reste) for (const v of f.valeurs(x)) if (v.cle) choix.get(v.cle)!.n++
    const rang = (cle: string) => f.ordre?.indexOf(cle) ?? -1
    return {
      cle: f.cle, titre: f.titre,
      choix: [...choix.values()].sort((a, b) => rang(a.cle) - rang(b.cle) || a.nom.localeCompare(b.nom, 'fr')),
    }
  }).filter(g => g.choix.length > 1 || choisis[g.cle]!.length))

  const nombre = computed(() => Object.values(choisis).reduce((n, c) => n + c.length, 0))
  function effacer() {
    for (const cle of Object.keys(choisis)) choisis[cle] = []
    recherche.value = ''
  }
  watch([choisis, recherche], () => {
    const query = { ...route.query }
    for (const [cle, valeurs] of [...Object.entries(choisis), ['q', recherche.value.trim() ? [recherche.value.trim()] : []] as const]) {
      if (valeurs.length) query[cle] = valeurs.join(',')
      else Reflect.deleteProperty(query, cle)
    }
    void routeur.replace({ query })
  })
  return { choisis, recherche, trouves, groupes, nombre, effacer }
}
