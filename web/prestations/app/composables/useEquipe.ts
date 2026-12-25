/** Accès à l'espace de l'équipe ; l'API vérifie aussi chaque rôle. */

export const GESTION = 'prestations:admin'
export const TERRAIN = 'prestations:terrain'

const PROFIL = 'prestations-profil'
const PROFIL_MS = 12 * 3600_000 // une journée de tournée

interface Profil { id: string; nom: string; roles: string[]; quand: number }

export function useEquipe() {
  const { attendre, aLeRole, utilisateur, jeton, rafraichir, deconnexion } = useSession()
  const adresse = useRuntimeConfig().public.apiPrestations as string
  const verifie = ref(false)
  const autorise = computed(() => aLeRole(GESTION) || aLeRole(TERRAIN))
  const estGestionnaire = computed(() => aLeRole(GESTION))

  /**
   * Sans réseau, la session ne peut pas se rouvrir : la personne connectée depuis moins de douze
   * heures sur ce téléphone retrouve sa tournée. Ce n'est qu'un affichage : rien ne se lit ni ne
   * s'écrit sur le serveur sans une vraie session.
   */
  async function retrouver() {
    const profil = lireLocal<Profil>(PROFIL)
    if (utilisateur.value) {
      const { id, nom, roles } = utilisateur.value
      if (autorise.value) ecrireLocal(PROFIL, { id, nom, roles, quand: Date.now() })
      return
    }
    if (!profil) return
    if (Date.now() - profil.quand > PROFIL_MS || await joignable(adresse)) {
      ecrireLocal(PROFIL, null)
      return
    }
    utilisateur.value = { id: profil.id, nom: profil.nom, roles: profil.roles, telephone: '', langue: 'fr' }
  }

  /** Le réseau est revenu après une ouverture sans réseau : la vraie session se rouvre. */
  async function rouvrir() {
    if (jeton.value || !await joignable(adresse)) return
    await rafraichir()
    await retrouver()
  }

  async function quitter() {
    ecrireLocal(PROFIL, null)
    ecrireLocal(TOURNEE_GARDEE, null)
    try {
      await deconnexion()
    } finally {
      await navigateTo('/connexion')
    }
  }

  onMounted(async () => {
    await attendre()
    await retrouver()
    verifie.value = true
  })
  return { verifie, autorise, estGestionnaire, utilisateur, rouvrir, quitter }
}
