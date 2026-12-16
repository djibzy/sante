/**
 * « J'ai publié » sans réseau : la marque reste sur le téléphone et part seule quand le réseau
 * revient (à l'ouverture de la page ou à l'événement `online` du navigateur).
 *
 * Ce qui est gardé : l'identifiant de la mission et l'heure du geste, rien d'autre (ni nom, ni
 * numéro, ni compteur). La copie suit les règles des brouillons (`useBrouillons`) : propre au
 * compte, sept jours au plus, effacée à la déconnexion.
 */
export interface MarqueEnAttente { affectation_id: string; publie_le: string }

const NOM = 'publications-sans-reseau'

/** Une erreur sans réponse du serveur : le réseau, pas un refus. */
export function estSansReseau(erreur: unknown): boolean {
  const e = erreur as { status?: number; response?: unknown } | null
  return !!e && e.status === undefined && !e.response
}

export function useEnvoisEnAttente() {
  const { lire, garder, oublier } = useBrouillons()
  const { appeler } = useApiCampagnes()
  const enAttente = ref<MarqueEnAttente[]>([])

  function relire() {
    enAttente.value = lire<MarqueEnAttente[]>(NOM)?.saisie ?? []
  }
  function ecrire(liste: MarqueEnAttente[]) {
    enAttente.value = liste
    if (liste.length) garder(NOM, liste)
    else oublier(NOM)
  }

  function mettreDeCote(marque: MarqueEnAttente) {
    relire()
    ecrire([...enAttente.value.filter(m => m.affectation_id !== marque.affectation_id), marque])
  }

  /** Envoie ce qui attend ; rend le nombre de marques parties, et les refus du serveur à dire au
   * bénévole (rapports fermés depuis 10 h le lendemain, mission annulée…). Une marque refusée est
   * retirée : il n'y a plus rien à envoyer. Une publication déjà déclarée ailleurs n'est pas un
   * refus à signaler. */
  async function envoyer(): Promise<{ parties: number; refus: string[] }> {
    relire()
    let parties = 0
    const restent: MarqueEnAttente[] = []
    const refus: string[] = []
    for (const m of enAttente.value) {
      try {
        await appeler('/api/v1/espace-benevole/digital/releves', {
          method: 'POST',
          body: { affectation_id: m.affectation_id, publie_le: m.publie_le, observe_le: new Date().toISOString(), lien_publication: '', mesures: {}, revision_attendue: 0 },
        })
        parties++
      } catch (e) {
        if (estSansReseau(e)) restent.push(m)
        else if (!estConflit(e)) refus.push(messageApi(e))
      }
    }
    ecrire(restent)
    return { parties, refus }
  }

  const attend = (affectationId: string) => enAttente.value.some(m => m.affectation_id === affectationId)

  return { enAttente, relire, mettreDeCote, envoyer, attend }
}
