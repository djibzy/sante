import type { Espace, Moi, Role } from '~/types/campagnes'

/**
 * Mon rôle et mon périmètre dans Campagnes. Le compte vient du service Comptes ; le rôle, lui,
 * est donné dans Campagnes (ou « propriétaire » dans le jeton). L'interface s'en sert pour
 * montrer les bons écrans : c'est l'API qui vérifie chaque droit.
 */
export const COORDINATION: Role[] = ['proprietaire', 'direction', 'responsable_benevoles']
export const PILOTAGE: Role[] = ['proprietaire', 'direction']

// Une seule lecture à la fois : l'en-tête, la page et son enveloppe la demandent ensemble.
let lecture: { compte: string; fin: Promise<void> } | null = null

export function useMoi() {
  const { attendre, utilisateur } = useSession()
  const { appeler } = useApiCampagnes()
  const moi = useState<Moi | null>('moi', () => null)
  const pret = useState('moi-pret', () => false)
  const erreurMoi = useState('moi-erreur', () => '')
  const pour = useState<string | null>('moi-compte', () => null)

  function lire(compte: string): Promise<void> {
    const fin = appeler<Moi>('/api/v1/moi')
      .then((recu) => {
        moi.value = recu
        pour.value = compte
        erreurMoi.value = ''
      })
      .catch((e) => {
        moi.value = null
        erreurMoi.value = messageApi(e)
      })
      .finally(() => {
        lecture = null
      })
    lecture = { compte, fin }
    return fin
  }

  /** Charge (ou recharge) mon contexte ; sans compte connecté, il est vide. */
  async function charger(force = false) {
    await attendre()
    const compte = utilisateur.value?.id ?? null
    if (!compte) {
      moi.value = null
      pour.value = null
      pret.value = true
      return
    }
    // Sans rôle, on relit à chaque écran : une demande peut avoir été acceptée entre-temps.
    if (force || pour.value !== compte || !moi.value?.role) {
      // Un autre compte vient de se connecter : rien de l'ancien ne s'affiche en attendant.
      if (pour.value !== compte) {
        moi.value = null
        pret.value = false
      }
      // La lecture en cours est celle d'un compte précédent : elle s'achève, puis on relit.
      if (lecture && lecture.compte !== compte) await lecture.fin
      await (lecture?.fin ?? lire(compte))
    }
    pret.value = true
  }

  /** À l'affichage d'une page : attend mon contexte, puis lance le chargement si j'ai un rôle admis. */
  function quandPret(action: () => unknown, roles?: Role[], pourEspaces?: Espace[]) {
    onMounted(async () => {
      await charger()
      const role = moi.value?.role
      // Un membre de l'équipe lié à sa fiche ouvre aussi les écrans du bénévole (voir AccesRole).
      const admis = !roles || (!!role && roles.includes(role)) || (roles.includes('benevole') && !!moi.value?.casquette_benevole)
      // Sans le second code exigé de mon rôle, l'API refuserait tout : rien ne se charge.
      if (role && admis && ouvreUnDe(pourEspaces) && !moi.value?.second_facteur_manquant) await action()
    })
  }

  const a = (...roles: Role[]) => !!moi.value?.role && roles.includes(moi.value.role)
  const pilote = computed(() => a(...PILOTAGE))
  const coordonne = computed(() => a(...COORDINATION))
  /** Mes espaces dans une campagne, dans l'ordre des écrans. */
  const espaces = computed<Espace[]>(() => moi.value?.espaces ?? [])
  const ouvre = (espace: Espace) => espaces.value.includes(espace)
  /** Un de ces espaces au moins est-il à moi ? Sans liste, l'écran n'en demande aucun. */
  const ouvreUnDe = (liste?: Espace[]) => !liste || liste.some(ouvre)
  /** Cette rubrique est-elle à moi ? Par son espace, par un espace voisin, ou en lecture. */
  function ouvreRubrique(r: Rubrique): boolean {
    const f = ficheRubrique(r)
    if (moi.value?.role === 'responsable_benevoles')
      return (f.page === 'benevoles' && !DE_LA_DIRECTION.includes(r)) || LUES_PAR_LE_RESPONSABLE.includes(r)
    return ouvre(f.page) || (!!f.aussi && ouvre(f.aussi))
  }

  return { espaces, ouvre, ouvreUnDe, ouvreRubrique, moi, pret, erreurMoi, charger, quandPret, a, pilote, coordonne, utilisateur }
}
