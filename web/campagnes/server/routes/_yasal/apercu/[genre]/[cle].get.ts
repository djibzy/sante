/**
 * Le titre et la phrase d'une page publique, pour l'aperçu de son lien : WhatsApp lit la page sans
 * exécuter ses scripts, et ces pages se remplissent dans le navigateur. Lu dans les listes ouvertes
 * à tous, sans compte, et gardé cinq minutes : ce qu'un visiteur ne voit pas n'a pas d'aperçu.
 */
import type { Catalogue, Evenement, RapportPublic } from '../../../../../app/types/campagnes'

interface Apercu { titre: string, description: string }
type Fiches = Map<string, Apercu>
const GARDE = 300_000
const lectures = new Map<string, { fiches: Fiches, lue: number, relireApres: number }>()

const LECTEURS: Record<string, (lire: <T>(chemin: string) => Promise<T>) => Promise<Fiches>> = {
  async campagne(lire) {
    const { campagnes } = await lire<Catalogue>('/api/v1/catalogue')
    return new Map(campagnes.map(c => [c.reference, { titre: c.nom, description: c.slogan || c.theme }]))
  },
  async mission(lire) {
    const { missions } = await lire<Catalogue>('/api/v1/catalogue')
    return new Map(missions.map(m => [m.id, { titre: m.titre, description: `Mission bénévole, campagne ${m.nom_campagne}` }]))
  },
  async evenement(lire) {
    const { evenements } = await lire<{ evenements: Evenement[] }>('/api/v1/evenements')
    return new Map(evenements.map(e => [e.id, { titre: e.titre, description: `${e.libelle_genre}, campagne ${e.nom_campagne}` }]))
  },
  async rapport(lire) {
    const rapports = await lire<RapportPublic[]>('/api/v1/rapports')
    return new Map(rapports.map(r => [r.campagne, { titre: r.titre, description: `${r.nom_campagne}, par ${r.organisateur}` }]))
  },
}

export default defineEventHandler(async (event): Promise<Apercu | null> => {
  const genre = getRouterParam(event, 'genre') ?? ''
  const lecteur = Object.hasOwn(LECTEURS, genre) ? LECTEURS[genre] : undefined
  if (!lecteur) throw createError({ statusCode: 404 })
  const config = useRuntimeConfig(event)
  const cle = getRouterParam(event, 'cle') ?? ''
  const connue = lectures.get(genre)
  // Une page annoncée à l'instant se partage aussitôt : absente de la liste gardée, on relit, au plus toutes les 15 secondes.
  const nouvelle = connue && !connue.fiches.has(cle) && Date.now() >= connue.lue + 15_000
  if (!connue || nouvelle || Date.now() >= connue.relireApres) {
    // En panne : on garde la dernière lecture et on réessaie dans une minute.
    lectures.set(genre, { fiches: connue?.fiches ?? new Map(), lue: Date.now(), relireApres: Date.now() + 60_000 })
    try {
      const baseURL = String(config.apiCampagnesInterne || config.public.apiCampagnes)
      const fiches = await lecteur(chemin => $fetch(chemin, { baseURL, timeout: 2000, retry: 0 }) as Promise<never>)
      lectures.set(genre, { fiches, lue: Date.now(), relireApres: Date.now() + GARDE })
    } catch {
      console.warn('Campagnes ne répond pas : liens partagés sans leur titre')
    }
  }
  return lectures.get(genre)?.fiches.get(cle) ?? null
})
