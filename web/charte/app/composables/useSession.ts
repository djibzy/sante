/**
 * Session de la personne connectée.
 *
 * Le jeton d'accès reste en mémoire ; le jeton de rafraîchissement vit dans un cookie
 * httpOnly posé par le service Comptes, invisible pour le JavaScript de la page.
 */
export interface Utilisateur {
  id: string
  nom: string
  telephone: string
  langue: string
  roles: string[]
  /** Le compte demande un second code à la connexion (application d'authentification). */
  second_facteur_actif?: boolean
}

/** Ce qu'il faut pour régler l'application d'authentification ; donné une seule fois. */
export interface CleSecondFacteur {
  cle: string
  lien: string
  qr: string
}

interface ReponseJetons {
  jeton_acces: string
  utilisateur: Utilisateur
}

// Un seul rafraîchissement à la fois : le jeton de rafraîchissement est à usage unique, deux
// envois simultanés feraient croire à un vol et couperaient toutes les sessions.
let rafraichissementEnCours: Promise<void> | null = null

export function useSession() {
  const config = useRuntimeConfig()
  const jeton = useState<string | null>('jeton', () => null)
  const utilisateur = useState<Utilisateur | null>('utilisateur', () => null)
  const prete = useState('session-prete', () => false)

  const appeler = <T>(chemin: string, body?: Record<string, unknown>) =>
    $fetch<T>(chemin, {
      baseURL: config.public.apiComptes,
      method: 'POST',
      body,
      credentials: 'include',
      headers: { 'X-Client': 'web', ...(jeton.value ? { Authorization: `Bearer ${jeton.value}` } : {}) },
    })

  function ouvrir(reponse: ReponseJetons) {
    jeton.value = reponse.jeton_acces
    utilisateur.value = reponse.utilisateur
    prete.value = true
  }

  function fermer() {
    jeton.value = null
    utilisateur.value = null
  }

  /** `secondFacteur` : le code de l'application, si le compte en demande un (voir secondFacteurAttendu). */
  async function connexion(telephone: string, motDePasse: string, secondFacteur?: string) {
    ouvrir(await appeler<ReponseJetons>('/api/v1/auth/connexion', {
      telephone, mot_de_passe: motDePasse, appareil: 'navigateur',
      ...(secondFacteur?.trim() ? { second_facteur: secondFacteur.trim() } : {}),
    }))
  }

  /** Mini-app Telegram : la session d'un compte relié au bot s'ouvre avec les données signées
   * par Telegram (erreur « non_relie » sinon : la personne se connecte, ou achète sans compte). */
  async function connexionTelegram(initData: string) {
    ouvrir(await appeler<ReponseJetons>('/api/v1/auth/telegram/mini-app', { init_data: initData }))
  }

  /** Mini-app Telegram, une fois connecté : relie ce Telegram au compte. */
  async function lierTelegram(initData: string) {
    await appeler('/api/v1/auth/telegram/mini-app/liaison', { init_data: initData })
  }

  async function inscription(donnees: Record<string, unknown>) {
    ouvrir(await appeler<ReponseJetons>('/api/v1/auth/inscription', donnees))
  }

  /** Mot de passe oublié : un code part par SMS (même réponse si le numéro n'a pas de compte). */
  async function demanderCode(telephone: string): Promise<string> {
    const { message } = await appeler<{ message: string }>('/api/v1/auth/mot-de-passe-oublie', { telephone })
    return message
  }

  /** Nouveau mot de passe avec le code reçu : la personne est connectée, ses autres sessions coupées. */
  async function reinitialiser(telephone: string, code: string, motDePasse: string, secondFacteur?: string) {
    ouvrir(await appeler<ReponseJetons>('/api/v1/auth/reinitialisation', {
      telephone, code, mot_de_passe: motDePasse,
      ...(secondFacteur?.trim() ? { second_facteur: secondFacteur.trim() } : {}),
    }))
  }

  async function changerMotDePasse(actuel: string, nouveau: string) {
    ouvrir(await appeler<ReponseJetons>('/api/v1/auth/mot-de-passe', { actuel, nouveau }))
  }

  /** Second code de connexion : la clé à mettre dans l'application (rien ne change avant l'activation). */
  function preparerSecondFacteur(motDePasse: string) {
    return appeler<CleSecondFacteur>('/api/v1/auth/second-facteur/preparation', { mot_de_passe: motDePasse })
  }

  /** Le premier code de l'application l'active ; les autres sessions du compte sont fermées. */
  async function activerSecondFacteur(code: string) {
    ouvrir(await appeler<ReponseJetons>('/api/v1/auth/second-facteur/activation', { code: code.trim() }))
  }

  async function retirerSecondFacteur(motDePasse: string, code: string) {
    ouvrir(await appeler<ReponseJetons>('/api/v1/auth/second-facteur/retrait', {
      mot_de_passe: motDePasse, code: code.trim(),
    }))
  }

  /** Données du compte (service Comptes), pour les télécharger. */
  function mesDonnees() {
    return $fetch<Record<string, unknown>>('/api/v1/auth/mes-donnees', {
      baseURL: config.public.apiComptes,
      headers: jeton.value ? { Authorization: `Bearer ${jeton.value}` } : {},
    })
  }

  /** Supprime le compte ; le jeton d'accès reste valable quelques minutes pour les autres produits. */
  /** Avant de faire effacer les produits : le mot de passe est-il le bon ? Rien ne change. */
  async function verifierAvantSuppression(motDePasse: string) {
    await appeler('/api/v1/auth/suppression/verification', { mot_de_passe: motDePasse })
  }

  /** En dernier, une fois chaque produit effacé : après, la personne ne peut plus se reconnecter. */
  async function supprimerCompte(motDePasse: string) {
    await appeler('/api/v1/auth/suppression', { mot_de_passe: motDePasse })
  }

  function rafraichir(): Promise<void> {
    rafraichissementEnCours ??= appeler<ReponseJetons>('/api/v1/auth/rafraichir')
      .then(ouvrir)
      .catch(fermer)
      .finally(() => {
        prete.value = true
        rafraichissementEnCours = null
      })
    return rafraichissementEnCours
  }

  /** Attend que la session ait été reprise au chargement de la page (ou constatée absente). */
  async function attendre() {
    if (!prete.value) await rafraichir()
  }

  async function deconnexion() {
    try {
      await appeler('/api/v1/auth/deconnexion')
    } finally {
      fermer()
    }
  }

  // Même règle que l'API : l'administrateur général a tous les rôles.
  const aLeRole = (role: string) => {
    const roles = utilisateur.value?.roles ?? []
    return roles.includes(role) || roles.includes('admin')
  }

  return {
    jeton, utilisateur, prete, connexion, connexionTelegram, lierTelegram, inscription, demanderCode, reinitialiser, changerMotDePasse,
    mesDonnees, verifierAvantSuppression, supprimerCompte, fermer, rafraichir, attendre, deconnexion, aLeRole,
    preparerSecondFacteur, activerSecondFacteur, retirerSecondFacteur,
  }
}

/**
 * Le compte demande un second code : « requis » quand il manque (le mot de passe était bon),
 * « invalide » quand celui saisi est faux ou a déjà servi. Sinon rien : une autre erreur.
 */
export function secondFacteurAttendu(erreur: unknown): 'requis' | 'invalide' | null {
  const code = (erreur as { data?: { detail?: { code?: unknown } } })?.data?.detail?.code
  if (code === 'second_facteur_requis') return 'requis'
  if (code === 'second_facteur_invalide') return 'invalide'
  return null
}

/** Message lisible à partir d'une erreur renvoyée par une API. */
export function messageErreur(erreur: unknown): string {
  const detail = (erreur as { data?: { detail?: unknown } })?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return 'Vérifiez les champs du formulaire.'
  if (detail && typeof detail === 'object' && 'message' in detail) return String((detail as { message: unknown }).message)
  return 'Le service ne répond pas. Vérifiez votre connexion et réessayez.'
}

/** Chemin de retour après connexion : seulement un chemin interne au site. */
export function cheminDeRetour(valeur: unknown): string {
  return typeof valeur === 'string' && valeur.startsWith('/') && !valeur.startsWith('//')
    ? valeur
    : '/'
}
