// L'espace de gestion réunit ce que chaque outil garde chez lui (`/api/v1/accords`, socle.publication)
// et ce que Comptes sait de l'équipe (`/api/v1/gestion`). Un outil en panne n'empêche pas les autres.
export interface Ligne { nom: string, valeur: string, avant: string | null }
export interface Demande {
  id: string
  genre: string
  nom: string
  titre: string
  auteur_id: string | null
  cree_le: string
  etat: 'en_attente' | 'approuvee' | 'renvoyee' | 'annulee'
  motif: string
  chemin: string
  version: string | null
  lignes: Ligne[]
}
export interface Brouillon { id: string, titre: string, genre: string, chemin: string, auteur_id: string | null, modifie_le: string, reste: string }
export interface File { nom: string, nombre: number, chemin: string }
interface Tableau { a_approuver: Demande[], brouillons: Brouillon[], files: File[] }
export interface Personne { compte_id: string, nom: string, telephone: string, roles: string[], direction: boolean, publications: string[], telegram: boolean }
export interface Tache { id: string, compte_id: string, titre: string, details: string, echeance: string | null, fait_le: string | null, cree_le: string }
interface Espace { genres: { code: string, nom: string }[], equipe: Personne[], taches: Tache[], rappels: Record<string, string> }

type Cle = 'annuaire' | 'professionnels' | 'formation' | 'campagnes'
type DeLOutil<T> = T & { outil: Cle }

export function useGestion() {
  const config = useRuntimeConfig().public
  const comptes = useApi(config.apiComptes)
  const outils = {
    annuaire: { nom: 'Annuaire', site: config.siteAnnuaire, api: useApi(config.apiAnnuaire) },
    professionnels: { nom: 'Professionnels', site: config.siteProfessionnels, api: useApi(config.apiProfessionnels) },
    formation: { nom: 'Formation', site: config.siteFormation, api: useApi(config.apiFormation) },
    campagnes: { nom: 'Campagnes', site: config.siteCampagnes, api: useApi(config.apiCampagnes) },
  }
  const cles = Object.keys(outils) as Cle[]

  const espace = useState<Espace | null>('gestion-espace', () => null)
  const tableaux = useState<Partial<Record<Cle, Tableau>>>('gestion-tableaux', () => ({}))
  const muets = useState<Cle[]>('gestion-muets', () => [])
  // L'outil répond, mais ce compte n'y dirige rien (Campagnes a son propre rôle de propriétaire).
  const refuses = useState<Cle[]>('gestion-refuses', () => [])
  const direction = useState<Personne[]>('gestion-direction', () => []) // celle de Campagnes

  async function lire(cle: Cle) {
    try {
      // Attendre d'abord : les outils répondent en même temps, chacun complète ce que les autres ont mis.
      const lu = await outils[cle].api.appeler<Tableau>('/api/v1/accords')
      tableaux.value = { ...tableaux.value, [cle]: lu }
      muets.value = muets.value.filter(c => c !== cle)
    } catch (e) {
      refuses.value = (e as { status?: number }).status === 403 ? [...new Set([...refuses.value, cle])] : refuses.value.filter(c => c !== cle)
      const { [cle]: _, ...autres } = tableaux.value
      tableaux.value = autres
      muets.value = [...new Set([...muets.value, cle])]
    }
  }
  const lireEspace = async () => { espace.value = await comptes.appeler<Espace>('/api/v1/gestion') }

  /** Les accès de Campagnes vivent dans Campagnes : sa direction rejoint l'équipe ici. */
  async function lireDirection() {
    try {
      const membres = await outils.campagnes.api.appeler<{ compte_id: string, nom: string }[]>('/api/v1/accords/equipe')
      direction.value = membres.map(m => ({ ...m, telephone: '', roles: ['campagnes:direction'], direction: false, publications: [], telegram: false }))
    } catch {
      direction.value = []
    }
  }
  const toutLire = () => Promise.all([lireEspace(), lireDirection(), ...cles.map(lire)])

  const equipe = computed<Personne[]>(() => {
    const connus = (espace.value?.equipe ?? []).map((p) => {
      const ici = direction.value.some(d => d.compte_id === p.compte_id)
      return ici ? { ...p, roles: [...p.roles, 'campagnes:direction'] } : p
    })
    const nouveaux = direction.value.filter(d => !connus.some(p => p.compte_id === d.compte_id))
    return [...connus, ...nouveaux].sort((a, b) => a.nom.localeCompare(b.nom, 'fr'))
  })
  const nomDe = (compte: string | null) => equipe.value.find(p => p.compte_id === compte)?.nom ?? ''

  function reunir<K extends keyof Tableau>(quoi: K) {
    return computed(() => cles.flatMap(outil =>
      ((tableaux.value[outil]?.[quoi] ?? []) as Tableau[K][number][]).map(e => ({ ...e, outil }) as DeLOutil<Tableau[K][number]>)))
  }
  const aApprouver = computed(() => [...reunir('a_approuver').value].sort((a, b) => a.cree_le.localeCompare(b.cree_le)))
  const brouillons = computed(() => [...reunir('brouillons').value].sort((a, b) => a.modifie_le.localeCompare(b.modifie_le)))
  const files = reunir('files')

  async function decider(demande: DeLOutil<Demande>, accepte: boolean, motif = '') {
    try {
      await outils[demande.outil].api.appeler(`/api/v1/accords/${demande.id}/decision`, {
        method: 'POST', body: { accepte, motif, version: demande.version },
      })
    } finally {
      await lire(demande.outil) // un contenu modifié entre-temps se relit tout de suite
    }
  }
  const autoriser = (compte: string, publications: string[]) =>
    comptes.appeler(`/api/v1/gestion/equipe/${compte}/publications`, { method: 'PUT', body: { publications } }).then(lireEspace)
  const rappeler = (compte: string, objet: string, texte: string) =>
    comptes.appeler<{ telegram: boolean, telephone: string, le: string }>('/api/v1/gestion/rappels', {
      method: 'POST', body: { compte_id: compte, objet, texte },
    })
  const confier = (saisie: { compte_id: string, titre: string, details: string, echeance: string | null }) =>
    comptes.appeler<Tache>('/api/v1/gestion/taches', { method: 'POST', body: saisie }).then(lireEspace)
  const terminer = (tache: Tache) =>
    comptes.appeler<Tache>(`/api/v1/gestion/taches/${tache.id}/fait`, { method: 'POST', query: { fait: !tache.fait_le } })
  const retirer = (tache: Tache) =>
    comptes.appeler(`/api/v1/gestion/taches/${tache.id}`, { method: 'DELETE' }).then(lireEspace)

  // Ce que lit chaque membre de l'équipe.
  const mesTaches = () => comptes.appeler<Tache[]>('/api/v1/gestion/taches/miennes')
  async function mesDemandes(): Promise<DeLOutil<Demande>[]> {
    const lues = await Promise.all(cles.map(async (outil) => {
      try {
        return (await outils[outil].api.appeler<Demande[]>('/api/v1/accords/miennes')).map(d => ({ ...d, outil }))
      } catch {
        return [] // pas de compte dans cet outil, ou outil en panne
      }
    }))
    return lues.flat().sort((a, b) => b.cree_le.localeCompare(a.cree_le))
  }
  const reprendre = (demande: DeLOutil<Demande>) =>
    outils[demande.outil].api.appeler(`/api/v1/accords/${demande.id}`, { method: 'DELETE' })

  const lien = (e: { outil: Cle, chemin: string }) => `${outils[e.outil].site}${e.chemin}`
  const nomOutil = (cle: Cle) => outils[cle].nom

  return {
    espace, muets: computed(() => muets.value.filter(c => !refuses.value.includes(c))), refuses, equipe, nomDe, aApprouver, brouillons, files, toutLire, lireEspace, decider, autoriser, rappeler,
    confier, terminer, retirer, mesTaches, mesDemandes, reprendre, lien, nomOutil,
  }
}

/** « aujourd'hui », « hier », « depuis 6 jours ». */
export function depuis(iso: string): string {
  const jours = Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000)
  return jours < 1 ? 'depuis aujourd\'hui' : jours === 1 ? 'depuis hier' : `depuis ${jours} jours`
}
export const enRetard = (t: Tache) => !t.fait_le && !!t.echeance && t.echeance < new Date().toISOString().slice(0, 10)
