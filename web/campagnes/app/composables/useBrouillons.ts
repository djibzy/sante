/**
 * Copies de reprise d'une saisie longue, gardées dans ce navigateur. Si la page se ferme avant
 * l'enregistrement (fermeture pour inactivité, coupure, onglet fermé par erreur), la saisie se
 * retrouve au retour, pour le même compte.
 *
 * Réservé aux formulaires sans donnée nominative : aujourd'hui le cadrage d'une campagne, et les
 * « J'ai publié » faits sans réseau (identifiant de mission et heure, `useEnvoisEnAttente`). Une
 * fiche de bénévole ou une demande d'espace ne se garde jamais ainsi. Une copie vit sept jours au
 * plus et disparaît à l'enregistrement, au refus de la reprendre ou à la déconnexion.
 */
const PREFIXE = 'campagnes.brouillon.'
const DUREE = 7 * 86_400_000

export interface Copie<T> { le: number; saisie: T }

/** À la déconnexion : aucune copie ne reste sur ce poste, quel que soit le compte. */
export function oublierLesBrouillons() {
  try {
    for (const cle of Object.keys(localStorage)) {
      if (cle.startsWith(PREFIXE)) localStorage.removeItem(cle)
    }
  } catch {
    // stockage refusé : rien n'y a été gardé
  }
}

export function useBrouillons() {
  const { utilisateur } = useSession()
  const cle = (nom: string) => (utilisateur.value ? `${PREFIXE}${utilisateur.value.id}.${nom}` : null)

  function oublier(nom: string) {
    const ici = cle(nom)
    try {
      if (ici) localStorage.removeItem(ici)
    } catch {
      // voir oublierLesBrouillons
    }
  }

  function lire<T>(nom: string): Copie<T> | null {
    const ici = cle(nom)
    if (!ici) return null
    try {
      const copie = JSON.parse(localStorage.getItem(ici) ?? 'null') as Copie<T> | null
      if (copie && typeof copie.le === 'number' && copie.saisie && Date.now() - copie.le < DUREE) return copie
      if (copie) localStorage.removeItem(ici)
    } catch {
      // copie illisible : comme s'il n'y en avait pas
    }
    return null
  }

  function garder(nom: string, saisie: unknown) {
    const ici = cle(nom)
    try {
      if (ici) localStorage.setItem(ici, JSON.stringify({ le: Date.now(), saisie }))
    } catch {
      // stockage plein ou refusé : la saisie reste à l'écran, sans copie
    }
  }

  return { lire, garder, oublier }
}
