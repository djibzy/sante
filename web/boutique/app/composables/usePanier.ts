import type { EnTete } from '~/types/catalogue'
import type { Creation } from '~/utils/outils'
import type { CouleurFil, Ecriture } from '~/utils/broderie'

/**
 * Panier gardé sur l'appareil (localStorage) : il survit aux coupures de réseau et aux
 * rechargements. Les prix affichés ici sont indicatifs ; le serveur recalcule tout.
 */
export interface LignePanier {
  produit_id: string
  variante_id: string | null
  quantite: number
  personnalisation: string | null
  fil?: CouleurFil | null // couleur du fil ; vide : l'atelier choisit
  ecriture?: Ecriture | null
  couleur?: string | null // couleur de l'article, pour le montrer au panier
  couleur_hex?: string | null
  logo?: string | null // jeton du logo envoyé (l'image reste sur le serveur, privée)
  emplacement_logo?: string | null
  logo_vignette?: string | null // petite image du logo, pour le panier de cet appareil
  en_tete?: EnTete | null // papeterie : en-tête à imprimer
  numero_debut?: number | null // papeterie numérotée : premier numéro
  creation?: Creation | null // dessin fait dans un outil du site, sans image
  sur_devis?: boolean // demandé hors du catalogue : l'équipe donne le prix
  slug: string
  nom: string
  variante: string | null
  rayon_slug: string
  prix_indicatif: number | null
}

export interface ChoixLivraison {
  mode: 'retrait' | 'livraison'
  zone_id: string | null
  adresse: string
}

const CLE_PANIER = 'bibou-panier'
const CLE_SUIVIS = 'bibou-suivis'
const CLE_CODE = 'bibou-code-promo'
const CLE_CARTE = 'bibou-carte-cadeau'
const QUANTITE_MAX = 500

/** « Commander à nouveau » : ce qui vient d'être repris d'une commande, et ce qui ne l'a pas été. */
export interface Reprise {
  reference: string
  ajoutes: number
  ecartes: string[]
}

export interface SuiviLocal {
  reference: string
  cle: string
  cree_le: string
  est_devis: boolean
}

function lire<T>(cle: string, defaut: T): T {
  try {
    const brut = localStorage.getItem(cle)
    return brut ? (JSON.parse(brut) as T) : defaut
  } catch {
    return defaut
  }
}

function ecrire(cle: string, valeur: unknown) {
  try {
    localStorage.setItem(cle, JSON.stringify(valeur))
  } catch {
    // Navigation privée ou stockage plein : le panier reste en mémoire pour cette visite.
  }
}

export function usePanier() {
  const lignes = useState<LignePanier[]>('panier', () => [])
  const livraison = useState<ChoixLivraison>('livraison', () => ({ mode: 'retrait', zone_id: null, adresse: '' }))
  const suivis = useState<SuiviLocal[]>('suivis', () => [])
  // Code de réduction saisi au panier ; le serveur le vérifie au chiffrage puis à la commande.
  const codePromo = useState<string>('code-promo', () => '')
  // Carte cadeau à utiliser sur cette commande ; son montant ne vit que sur le serveur.
  const carteCadeau = useState<string>('carte-cadeau', () => '')
  const nombre = computed(() => lignes.value.reduce((total, l) => total + l.quantite, 0))
  const reprise = useState<Reprise | null>('panier-reprise', () => null)

  function restaurer() {
    lignes.value = lire<LignePanier[]>(CLE_PANIER, [])
    suivis.value = lire<SuiviLocal[]>(CLE_SUIVIS, [])
    codePromo.value = lire<string>(CLE_CODE, '')
    carteCadeau.value = lire<string>(CLE_CARTE, '')
  }

  function choisirCarte(code: string) {
    carteCadeau.value = code.trim().toUpperCase().slice(0, 30)
    ecrire(CLE_CARTE, carteCadeau.value)
  }

  function choisirCode(code: string) {
    codePromo.value = code.trim().toUpperCase().slice(0, 30)
    ecrire(CLE_CODE, codePromo.value)
  }

  function enregistrer() {
    ecrire(CLE_PANIER, lignes.value)
  }

  function ajouter(ligne: LignePanier) {
    const meme = lignes.value.find(l =>
      l.produit_id === ligne.produit_id
      && l.variante_id === ligne.variante_id
      && (l.personnalisation ?? '') === (ligne.personnalisation ?? '')
      && (l.fil ?? null) === (ligne.fil ?? null)
      && (l.ecriture ?? null) === (ligne.ecriture ?? null)
      && (l.logo ?? '') === (ligne.logo ?? '')
      && (l.emplacement_logo ?? '') === (ligne.emplacement_logo ?? '')
      && JSON.stringify(l.en_tete ?? null) === JSON.stringify(ligne.en_tete ?? null)
      && (l.numero_debut ?? null) === (ligne.numero_debut ?? null)
      && !!l.sur_devis === !!ligne.sur_devis
      && JSON.stringify(l.creation ?? null) === JSON.stringify(ligne.creation ?? null))
    if (meme) meme.quantite = Math.min(meme.quantite + ligne.quantite, QUANTITE_MAX)
    else lignes.value.push({ ...ligne, quantite: Math.min(ligne.quantite, QUANTITE_MAX) })
    enregistrer()
  }

  function changerQuantite(index: number, quantite: number) {
    const ligne = lignes.value[index]
    if (!ligne) return
    if (quantite <= 0) lignes.value.splice(index, 1)
    else ligne.quantite = Math.min(quantite, QUANTITE_MAX)
    enregistrer()
  }

  function vider() {
    lignes.value = []
    enregistrer()
    choisirCode('') // le code accompagnait ce panier-là
    choisirCarte('')
    useCadeau().oublier() // le cadeau aussi
  }

  function retenirSuivi(suivi: SuiviLocal) {
    suivis.value = [suivi, ...suivis.value.filter(s => s.reference !== suivi.reference)].slice(0, 20)
    ecrire(CLE_SUIVIS, suivis.value)
  }

  /** Ce que l'API attend : identifiants et quantités, jamais de prix. */
  const demande = computed(() => lignes.value.map(l => ({
    produit_id: l.produit_id,
    variante_id: l.variante_id,
    quantite: l.quantite,
    personnalisation: l.personnalisation,
    fil: l.personnalisation ? l.fil ?? null : null,
    ecriture: l.personnalisation ? l.ecriture ?? null : null,
    logo: l.logo ?? null,
    emplacement_logo: l.logo ? l.emplacement_logo ?? null : null,
    en_tete: l.en_tete ?? null,
    numero_debut: l.numero_debut ?? null,
    creation: l.creation ?? null,
    sur_devis: !!l.sur_devis,
  })))

  return {
    lignes, livraison, suivis, nombre, demande, codePromo, carteCadeau, reprise,
    restaurer, ajouter, changerQuantite, vider, retenirSuivi, choisirCode, choisirCarte,
  }
}
