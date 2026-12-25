import type { Correction, PaquetHorsLigne } from '~/types/formation'

/**
 * Travailler sans réseau. L'étudiant garde un exercice sur son téléphone ; il le fait plus tard,
 * et ses réponses partent au retour du réseau. Tout tient dans ce navigateur, rattaché au compte :
 * un autre compte ouvert sur le même téléphone n'envoie pas les réponses à sa place.
 */
interface Garde { le: string, paquet: PaquetHorsLigne }
interface Envoi { envoi_id: string, serie: string, titre: string, reponses: { question_id: string, choix: number[] }[], refus?: string }
interface Reserve { compte: string, gardes: Garde[], envois: Envoi[] }

const CLE = 'formation-hors-ligne'
let enCours: Promise<void> | null = null

export function useHorsLigne() {
  const { appeler } = useApiFormation()
  const { utilisateur, attendre, rafraichir } = useSession()
  const enLigne = useState('formation-en-ligne', () => true)
  const reserve = useState<Reserve>('formation-reserve', () => ({ compte: '', gardes: [], envois: [] }))
  const envoyes = useState<string[]>('formation-envoyes', () => []) // titres partis depuis l'ouverture

  function relire() {
    try {
      const lue = JSON.parse(localStorage.getItem(CLE) ?? 'null') as Reserve | null
      if (lue && Array.isArray(lue.gardes) && Array.isArray(lue.envois)) reserve.value = lue
    } catch { /* rien de gardé, ou mémoire refusée */ }
  }
  function ecrire(suite: Reserve) {
    localStorage.setItem(CLE, JSON.stringify(suite)) // plein ou refusé : l'erreur remonte
    reserve.value = suite
  }
  const estGarde = (serie: string) => reserve.value.gardes.some(g => g.paquet.serie.id === serie)
  const duCompte = () => !reserve.value.compte || reserve.value.compte === utilisateur.value?.id

  async function garder(serie: string) {
    const paquet = await appeler<PaquetHorsLigne>(`/api/v1/series/${serie}/hors-ligne`)
    relire()
    const { gardes, envois } = duCompte() ? reserve.value : { gardes: [], envois: [] }
    try {
      ecrire({
        compte: utilisateur.value!.id, envois,
        gardes: [...gardes.filter(g => g.paquet.serie.id !== serie), { le: new Date().toISOString(), paquet }],
      })
    } catch {
      throw Object.assign(new Error('mémoire'), { data: { detail: 'Ce téléphone n\'a plus de place pour cet exercice. Enlevez-en un autre.' } })
    }
    await installer()
  }
  function enlever(serie: string) {
    ecrire({ ...reserve.value, gardes: reserve.value.gardes.filter(g => g.paquet.serie.id !== serie) })
  }
  /** À la déconnexion, et quand l'étudiant efface ses données. */
  function vider() {
    reserve.value = { compte: '', gardes: [], envois: [] }
    try { localStorage.removeItem(CLE) } catch { /* rien n'était gardé */ }
  }

  /** L'application elle-même se garde au premier exercice gardé : pas avant, le réseau coûte cher. */
  async function installer() {
    if (import.meta.dev || !('serviceWorker' in navigator)) return
    try {
      const inscrit = await navigator.serviceWorker.register('/sw.js')
      const nouveau = inscrit.installing ?? inscrit.waiting
      if (inscrit.active || !nouveau) return
      // Prête, ou abandonnée si le réseau a coupé : « ready » n'arriverait alors jamais.
      await new Promise<void>((fini) => {
        const voir = () => { if (['activated', 'redundant'].includes(nouveau.state)) fini() }
        nouveau.addEventListener('statechange', voir)
        voir()
      })
    } catch { /* navigateur sans service worker : la page doit rester ouverte */ }
  }

  function finir(paquet: PaquetHorsLigne, reponses: Envoi['reponses']) {
    ecrire({
      ...reserve.value,
      envois: [...reserve.value.envois.filter(e => e.serie !== paquet.serie.id), { envoi_id: identifiant(), serie: paquet.serie.id, titre: paquet.serie.titre, reponses }],
    })
    return envoyer()
  }

  /** Un seul envoi à la fois. Un refus du serveur (série fermée, accès terminé) se lit à l'écran. */
  function envoyer(): Promise<void> {
    enCours ??= (async () => {
      relire()
      if (!reserve.value.envois.some(e => !e.refus)) return
      if (!navigator.onLine) return
      await attendre()
      if (!utilisateur.value) await rafraichir() // page ouverte sans réseau : la session n'a pas pu être reprise
      if (!utilisateur.value || !duCompte()) return
      for (const envoi of reserve.value.envois.filter(e => !e.refus)) {
        try {
          await appeler(`/api/v1/series/${envoi.serie}/hors-ligne`, { method: 'POST', body: { envoi_id: envoi.envoi_id, reponses: envoi.reponses } })
          relire()
          ecrire({ ...reserve.value, envois: reserve.value.envois.filter(e => e.envoi_id !== envoi.envoi_id) })
          envoyes.value = [...envoyes.value, envoi.titre]
        } catch (e) {
          const statut = (e as { status?: number }).status ?? 0
          if (![403, 404, 409, 422].includes(statut)) return // réseau ou service : au prochain essai
          ecrire({ ...reserve.value, envois: reserve.value.envois.map(x => (x.envoi_id === envoi.envoi_id ? { ...x, refus: messageErreur(e) } : x)) })
        }
      }
    })().catch(() => {}).finally(() => { enCours = null })
    return enCours
  }
  const oublier = (envoi: string) => ecrire({ ...reserve.value, envois: reserve.value.envois.filter(e => e.envoi_id !== envoi) })

  return { enLigne, reserve, envoyes, relire, estGarde, garder, enlever, vider, finir, envoyer, oublier }
}

/** Corrigée sur le téléphone ; la note qui compte se calcule sur le serveur. */
export function corrigerIci(question: PaquetHorsLigne['questions'][number], choix: number[]): Correction {
  const { image: _, ...reste } = question
  const memes = choix.length === question.bonnes.length && question.bonnes.every(b => choix.includes(b))
  return { ...reste, votre_choix: choix, correcte: memes, hors_delai: false }
}

/** crypto.randomUUID n'existe pas sur une page sans HTTPS (site d'essai). */
function identifiant(): string {
  const o = crypto.getRandomValues(new Uint8Array(16))
  o[6] = (o[6]! & 0x0f) | 0x40
  o[8] = (o[8]! & 0x3f) | 0x80
  const h = [...o].map(x => x.toString(16).padStart(2, '0')).join('')
  return [h.slice(0, 8), h.slice(8, 12), h.slice(12, 16), h.slice(16, 20), h.slice(20)].join('-')
}
