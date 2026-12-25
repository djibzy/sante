import type { LigneCommande, Mode, Produit } from '~/types/marche'

/**
 * Panier gardé sur l'appareil : il survit aux coupures de réseau. Il ne contient que des
 * identifiants et des quantités ; prix et stock viennent toujours du serveur (POST /panier).
 */
export interface LignePanier { produit_id: string, choix: string | null, quantite: number }
/** La clé tirée au sort à la commande : elle ouvre le suivi sans compte. */
export interface Suivi { reference: string, cle: string, cree_le: string }
export interface Coordonnees { nom: string, telephone: string, adresse: string }

const QUANTITE_MAX = 100
const LIGNES_MAX = 40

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
    // Navigation privée ou stockage plein : gardé en mémoire pour cette visite.
  }
}

export function usePanier() {
  const lignes = useState<LignePanier[]>('panier', () => [])
  const mode = useState<Mode>('mode', () => 'livraison')
  // Par boutique : une autre façon de recevoir que le reste du panier, et la zone de livraison.
  const modes = useState<Record<string, Mode>>('modes', () => ({}))
  const zones = useState<Record<string, string>>('zones', () => ({}))
  const suivis = useState<Suivi[]>('suivis', () => [])
  const annonce = useState('panier-annonce', () => '')
  const restaure = useState('panier-restaure', () => false)
  const nombre = computed(() => lignes.value.reduce((n, l) => n + l.quantite, 0))

  /** Une fois par visite : dès qu'un écran en a besoin, sinon quand la page est prête. */
  function restaurer() {
    if (restaure.value) return
    restaure.value = true
    lignes.value = lire<LignePanier[]>('marche-panier', [])
    mode.value = lire<Mode>('marche-mode', 'livraison')
    modes.value = lire<Record<string, Mode>>('marche-modes', {})
    zones.value = lire<Record<string, string>>('marche-zones', {})
    suivis.value = lire<Suivi[]>('marche-suivis', [])
  }
  const garder = () => ecrire('marche-panier', lignes.value)

  function ajouter(produit: Pick<Produit, 'id' | 'nom'>, choix: string | null = null, quantite = 1) {
    const meme = lignes.value.find(l => l.produit_id === produit.id && l.choix === choix)
    if (!meme && lignes.value.length >= LIGNES_MAX) {
      annonce.value = `Votre panier est plein : ${LIGNES_MAX} produits différents au plus.`
      return
    }
    if (meme) meme.quantite = Math.min(meme.quantite + quantite, QUANTITE_MAX)
    else lignes.value.push({ produit_id: produit.id, choix, quantite })
    garder()
    annonce.value = `${produit.nom} : ajouté au panier.`
  }
  function changer(produit_id: string, choix: string | null, quantite: number) {
    const ligne = lignes.value.find(l => l.produit_id === produit_id && l.choix === choix)
    if (!ligne) return
    if (quantite <= 0) lignes.value = lignes.value.filter(l => l !== ligne)
    else ligne.quantite = Math.min(quantite, QUANTITE_MAX)
    garder()
  }
  function retirer(produits: string[]) {
    lignes.value = lignes.value.filter(l => !produits.includes(l.produit_id))
    garder()
  }
  function vider() {
    lignes.value = []
    modes.value = {}
    ecrire('marche-modes', {})
    garder()
  }
  function choisirMode(choisi: Mode) {
    mode.value = choisi
    modes.value = {} // le choix vaut pour toutes les boutiques
    ecrire('marche-mode', choisi)
    ecrire('marche-modes', {})
  }
  const dernieres = <T>(valeurs: Record<string, T>): Record<string, T> => Object.fromEntries(Object.entries(valeurs).slice(-40))
  function choisirModeBoutique(boutique: string, choisi: Mode) {
    modes.value = dernieres({ ...modes.value, [boutique]: choisi })
    ecrire('marche-modes', modes.value)
  }
  function choisirZone(boutique: string, zone: string) {
    zones.value = dernieres({ ...zones.value, [boutique]: zone })
    ecrire('marche-zones', zones.value)
  }
  /** Commander de nouveau : ce qui a été reçu retourne au panier, qui dit les prix du jour. */
  function reprendre(anciennes: LigneCommande[]) {
    restaurer()
    for (const l of anciennes) {
      if (l.produit_id && !l.retiree) ajouter({ id: l.produit_id, nom: l.nom }, l.cle_choix || null, l.quantite)
    }
    annonce.value = ''
  }
  function retenirSuivi(suivi: Suivi) {
    suivis.value = [suivi, ...suivis.value.filter(s => s.reference !== suivi.reference)].slice(0, 20)
    ecrire('marche-suivis', suivis.value)
  }

  return {
    lignes, mode, modes, zones, suivis, nombre, annonce, restaure, restaurer, ajouter, changer, retirer, vider,
    choisirMode, choisirModeBoutique, choisirZone, reprendre, retenirSuivi,
  }
}

/** Nom, numéro et adresse de la dernière commande, gardés sur ce téléphone seulement. */
export const lireCoordonnees = () => lire<Coordonnees>('marche-coordonnees', { nom: '', telephone: '', adresse: '' })
export const garderCoordonnees = (c: Coordonnees) => ecrire('marche-coordonnees', c)

/** La clé d'un envoi : gardée tant que la réponse n'est pas arrivée. Après une coupure, le même
 * envoi rend la même commande au lieu d'en créer deux. */
export function cleEnvoi(contenu: string): string {
  const garde = lire<{ contenu: string, cle: string } | null>('marche-envoi', null)
  if (garde?.contenu === contenu) return garde.cle
  const cle = Array.from(crypto.getRandomValues(new Uint8Array(16)), o => o.toString(16).padStart(2, '0')).join('')
  ecrire('marche-envoi', { contenu, cle })
  return cle
}
export const oublierEnvoi = () => ecrire('marche-envoi', null)
