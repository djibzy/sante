import type { Utilisateur } from './useSession'

/**
 * « Voir comme » : le gestionnaire parcourt un site comme un client, un vendeur, un bénévole…
 *
 * L'onglet porte un personnage inventé (?simulation=…). Tous ses appels passent par un seul point,
 * `fetch`, remplacé ici : ils partent avec le jeton du personnage, que seule la copie d'essai du
 * service accepte (socle.simulation). Sans ce jeton, rien ne part : jamais de repli sur le vrai
 * compte. Le reste de l'onglet est isolé de même (voir plugins/00.simulation.client.ts).
 */
export interface EtatSimulation {
  outil: string
  personnage: string
  libelle: string
  /** Pourquoi la simulation ne s'ouvre pas ; vide quand tout va bien. */
  refus: string
  /** Ce qui vient d'être retenu : un message, un appel. */
  avis: string
}
export interface PersonnageSimule { cle: string, libelle: string, description: string, chemin: string }
export interface OutilSimule { cle: string, libelle: string, sous_domaine: string, personnages: PersonnageSimule[] }
interface Ouverture { jeton_acces: string, expire_dans: number, libelle: string, utilisateur: Utilisateur | null }

export const PARAMETRE_SIMULATION = 'simulation'
const MARGE = 60_000 // un jeton se renouvelle une minute avant sa fin

// Dans le navigateur seulement : une page, un onglet, un personnage.
let fetchReel: typeof fetch | null = null
let vraiJeton: { valeur: string, fin: number } | null = null
let ouverture: (Ouverture & { fin: number }) | null = null
let enCours: Promise<Ouverture> | null = null

class Refus extends Error {}

const reponse = (statut: number, detail: string) =>
  new Response(JSON.stringify({ detail }), { status: statut, headers: { 'Content-Type': 'application/json' } })

export function useSimulation() {
  const etat = useState<EtatSimulation | null>('simulation', () => null)
  const publique = useRuntimeConfig().public as Record<string, unknown>
  const comptes = String(publique.apiComptes ?? '')

  function avertir(texte: string) {
    if (etat.value) etat.value = { ...etat.value, avis: texte }
  }

  /** Un appel au service Comptes avec le vrai compte : seulement pour ouvrir la simulation. */
  async function vraiAppel<T>(chemin: string, method: 'GET' | 'POST', body?: Record<string, unknown>, jeton = ''): Promise<T> {
    const recue = await (fetchReel ?? fetch)(`${comptes}${chemin}`, {
      method,
      credentials: 'include',
      headers: {
        'X-Client': 'web', 'Content-Type': 'application/json',
        ...(jeton ? { Authorization: `Bearer ${jeton}` } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    })
    const donnees = await recue.json().catch(() => null) as unknown
    if (recue.ok) return donnees as T
    if (recue.status === 401) throw new Refus('Connectez-vous d\'abord avec votre compte de gestionnaire.')
    throw new Refus(messageErreur({ data: donnees }))
  }

  async function compteReel(): Promise<string> {
    if (vraiJeton && vraiJeton.fin > Date.now()) return vraiJeton.valeur
    const { jeton_acces } = await vraiAppel<{ jeton_acces: string }>('/api/v1/auth/rafraichir', 'POST')
    vraiJeton = { valeur: jeton_acces, fin: Date.now() + 10 * 60_000 }
    return jeton_acces
  }

  /** Le personnage de cet onglet, et son jeton ; renouvelé quand il expire. */
  function ouvrir(renouveler = false): Promise<Ouverture> {
    if (ouverture && !renouveler && ouverture.fin > Date.now()) return Promise.resolve(ouverture)
    enCours ??= (async () => {
      const { outil, personnage } = etat.value!
      const recue = await vraiAppel<Ouverture>('/api/v1/auth/simulation', 'POST', { outil, personnage }, await compteReel())
      ouverture = { ...recue, fin: Date.now() + recue.expire_dans * 1000 - MARGE }
      etat.value = { ...etat.value!, libelle: recue.libelle, refus: '' }
      return recue
    })()
      .catch((e: unknown) => {
        ouverture = null
        const refus = e instanceof Refus ? e.message : 'Le service ne répond pas. Vérifiez votre connexion et réessayez.'
        etat.value = { ...etat.value!, refus }
        throw new Refus(refus)
      })
      .finally(() => { enCours = null })
    return enCours
  }

  /** Remplace `fetch` : l'unique passage vers les services, pour toute la vie de l'onglet. */
  function isoler(outil: string, personnage: string) {
    etat.value = { outil, personnage, libelle: '', refus: '', avis: '' }
    const reel = window.fetch.bind(window)
    fetchReel = reel
    const base = String(publique[`api${outil.charAt(0).toUpperCase()}${outil.slice(1)}`] ?? '')
    const versComptes = (url: URL) => !!comptes && comptes !== base && url.href.startsWith(`${new URL(comptes, location.href).origin}/`)
    const versProduit = (url: URL) => !!base && url.href.startsWith(`${new URL(base, location.href).origin}/`)

    window.fetch = async (entree, options) => {
      const requete = new Request(entree, options)
      const url = new URL(requete.url)
      if (!url.pathname.startsWith('/api/')) return await reel(requete)
      if (versComptes(url)) {
        const detail = 'Simulation : le compte ne se change pas ici. Choisissez un autre personnage dans le bandeau.'
        if (requete.method !== 'GET') avertir(detail)
        return reponse(409, detail)
      }
      if (!versProduit(url)) {
        // Un autre service : on lit ce qui est public, on n'écrit rien.
        if (requete.method !== 'GET') return reponse(409, 'Simulation : rien ne part vers les autres outils.')
        const publiqueSeule = new Request(requete, { credentials: 'omit' })
        publiqueSeule.headers.delete('Authorization')
        return await reel(publiqueSeule)
      }
      const essai = async (renouveler: boolean) => {
        const envoi = new Request(requete.clone(), { credentials: 'omit' })
        envoi.headers.set('Authorization', `Bearer ${(await ouvrir(renouveler)).jeton_acces}`)
        return await reel(envoi)
      }
      try {
        const premiere = await essai(false)
        // 401 : un jeton refusé, ou un visiteur qui demande une page réservée. Un seul nouvel essai.
        return premiere.status === 401 && !premiere.headers.has('X-Simulation') ? await essai(true) : premiere
      } catch (e) {
        if (e instanceof Refus) return reponse(409, e.message)
        throw e
      }
    }
  }

  /** Les outils que je peux simuler. Depuis une simulation, c'est mon vrai compte qui demande. */
  async function outils(jeton = ''): Promise<OutilSimule[]> {
    return await vraiAppel<OutilSimule[]>('/api/v1/auth/simulation', 'GET', undefined, jeton || await compteReel())
  }

  function adresse(chemin: string, personnage: string) {
    return `${chemin}${chemin.includes('?') ? '&' : '?'}${PARAMETRE_SIMULATION}=${personnage}`
  }

  /** Remet les exemples comme au départ. */
  async function recommencer() {
    const base = String(publique[`api${etat.value!.outil.charAt(0).toUpperCase()}${etat.value!.outil.slice(1)}`] ?? '')
    if (base) {
      const recue = await window.fetch(`${base}/api/v1/simulation/recommencer`, { method: 'POST' })
      if (!recue.ok) throw new Refus('Les exemples ne se remettent pas pour le moment.')
    }
    oublier()
    sessionStorage.setItem(PARAMETRE_SIMULATION, etat.value!.personnage)
  }

  /** Le panier, les brouillons : tout ce que cet onglet gardait. */
  function oublier() {
    try { sessionStorage.clear() } catch { /* stockage refusé : rien n'était gardé */ }
  }

  function quitter() {
    oublier()
    const domaine = String(publique.domaine ?? '')
    const accueil = domaine ? `https://${domaine}` : String(publique.siteAccueil ?? '')
    location.href = accueil || etat.value?.outil === 'accueil' ? `${accueil}/simulation` : '/'
  }

  return { etat, isoler, ouvrir, outils, adresse, recommencer, oublier, quitter, avertir }
}
