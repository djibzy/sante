/**
 * Travailler sans réseau. Une saisie de la tournée (enlèvement, dépôt, retour) qui ne peut pas partir
 * est gardée sur le téléphone, puis envoyée au retour du réseau, dans l'ordre. Chaque saisie porte
 * une clé : l'API reconnaît un renvoi et ne recompte pas. Si l'API la refuse (le bon a changé
 * entre-temps), elle reste affichée : la personne la renvoie ou l'abandonne, rien ne se perd seul.
 */
import type { Collecte } from '~/types/prestations'

export interface Saisie {
  cle: string
  personne: string
  /** « {reference} » : le bon de l'enlèvement qui attend lui aussi (voir `apres`). */
  chemin: string
  corps: Record<string, unknown>
  libelle: string
  contrat: string // référence du contrat, pour marquer son passage
  jour: string
  fait_le: string
  apres?: string // clé de l'enlèvement à envoyer d'abord
  refus?: string // réponse de l'API, si elle a refusé
}

export type NouvelleSaisie = Pick<Saisie, 'chemin' | 'corps' | 'libelle' | 'contrat' | 'jour' | 'apres'>

const RANGEMENT = 'prestations-saisies'
const DELAI_MS = 20_000
let envoiEnCours: Promise<void> | null = null

export function lireLocal<T>(nom: string): T | null {
  try {
    return JSON.parse(localStorage.getItem(nom) ?? 'null') as T | null
  } catch {
    return null // stockage refusé ou illisible : comme s'il était vide
  }
}

/** Faux si le téléphone n'a pas pu garder la valeur (stockage plein ou refusé). */
export function ecrireLocal(nom: string, valeur: unknown): boolean {
  try {
    if (valeur === null) localStorage.removeItem(nom)
    else localStorage.setItem(nom, JSON.stringify(valeur))
    return true
  } catch {
    return false
  }
}

/** Le réseau a manqué : ni l'API ni le serveur devant elle n'ont répondu. */
export function sansReponse(erreur: unknown): boolean {
  const statut = (erreur as { status?: number, statusCode?: number })?.status
    ?? (erreur as { statusCode?: number })?.statusCode
  return !statut || [502, 503, 504].includes(statut)
}

/** L'API répond-elle ? Même un refus prouve que le réseau est là. */
export async function joignable(adresse: string): Promise<boolean> {
  if (!navigator.onLine) return false
  try {
    await $fetch('/api/v1/offre', { baseURL: adresse, timeout: 5000 })
    return true
  } catch (e) {
    return !sansReponse(e)
  }
}

function nouvelleCle(): string {
  // randomUUID n'existe qu'en https ; le site d'essai s'ouvre parfois en http.
  if (typeof crypto.randomUUID === 'function') return crypto.randomUUID()
  const o = crypto.getRandomValues(new Uint8Array(16))
  o[6] = (o[6]! & 0x0F) | 0x40
  o[8] = (o[8]! & 0x3F) | 0x80
  const h = [...o].map(x => x.toString(16).padStart(2, '0')).join('')
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`
}

export function useHorsReseau() {
  const { appeler } = useApiPrestations()
  const adresse = useRuntimeConfig().public.apiPrestations as string
  const { jeton, utilisateur, rafraichir } = useSession()
  const toutes = useState<Saisie[]>('saisies-en-attente', () => [])
  const envoyees = useState('saisies-envoyees', () => 0) // augmente à chaque envoi : la tournée se relit
  const saisies = computed(() => toutes.value.filter(s => s.personne === utilisateur.value?.id))

  function garder(liste: Saisie[]): boolean {
    toutes.value = liste
    return ecrireLocal(RANGEMENT, liste.length ? liste : null)
  }

  function restaurer() {
    toutes.value = lireLocal<Saisie[]>(RANGEMENT) ?? []
  }

  const appelBorne = <T>(chemin: string, corps: Record<string, unknown>) => Promise.race([
    appeler<T>(chemin, { method: 'POST', body: corps }),
    new Promise<never>((_, refuser) => setTimeout(() => refuser(new Error('délai dépassé')), DELAI_MS)),
  ])

  /** Envoie la saisie, ou la garde si le réseau manque : la réponse est alors vide. */
  async function envoyer(saisie: NouvelleSaisie): Promise<Collecte | null> {
    const cle = nouvelleCle()
    const fait_le = new Date().toISOString()
    if (!saisie.apres && navigator.onLine) {
      try {
        return await appelBorne<Collecte>(saisie.chemin, { ...saisie.corps, cle })
      } catch (e) {
        if (!sansReponse(e)) throw e
      }
    }
    const entree: Saisie = { ...saisie, cle, fait_le, personne: utilisateur.value?.id ?? '' }
    if (!garder([...toutes.value, entree])) {
      toutes.value = toutes.value.filter(s => s.cle !== cle)
      throw Object.assign(new Error(), {
        data: { detail: 'Pas de réseau, et ce téléphone ne peut rien garder : notez ce compte sur papier.' },
      })
    }
    return null
  }

  async function vider() {
    if (!saisies.value.some(s => !s.refus)) return
    if (!jeton.value) {
      if (!await joignable(adresse)) return
      await rafraichir()
    }
    for (const { cle } of [...saisies.value]) {
      const saisie = toutes.value.find(s => s.cle === cle)
      if (!saisie || saisie.refus) continue
      if (saisie.apres && toutes.value.some(s => s.cle === saisie.apres)) continue // l'enlèvement d'abord
      try {
        const collecte = await appelBorne<Collecte>(saisie.chemin, {
          ...saisie.corps, cle, fait_le: saisie.fait_le,
        })
        garder(toutes.value
          .filter(s => s.cle !== cle)
          .map(s => (s.apres === cle
            ? { ...s, apres: undefined, chemin: s.chemin.replace('{reference}', collecte.reference) }
            : s)))
        envoyees.value++
      } catch (e) {
        const statut = (e as { status?: number }).status
        if (sansReponse(e) || statut === 401 || statut === 429) return // plus tard
        garder(toutes.value.map(s => (s.cle === cle ? { ...s, refus: messageErreur(e) } : s)))
      }
    }
  }

  /** Un seul envoi à la fois. */
  function reprendre(): Promise<void> {
    envoiEnCours ??= vider().finally(() => { envoiEnCours = null })
    return envoiEnCours
  }

  function reessayer(cle: string) {
    garder(toutes.value.map(s => (s.cle === cle ? { ...s, refus: undefined } : s)))
    return reprendre()
  }

  /** Abandonne une saisie, et le dépôt qui dépendait d'elle. */
  function abandonner(cle: string) {
    garder(toutes.value.filter(s => s.cle !== cle && s.apres !== cle))
  }

  return { saisies, envoyees, envoyer, reprendre, reessayer, abandonner, restaurer }
}
