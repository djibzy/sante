export interface Zone { nom: string, prix: number }
export interface Boutique {
  id: string
  slug: string
  nom: string
  type: string
  description: string
  quartier: string
  adresse: string
  horaires: string
  ouvre_a: string
  ferme_a: string
  /** 0 : lundi. */
  jours_fermes: number[]
  latitude: number | null
  longitude: number | null
  photo: string
  livre: boolean
  retrait: boolean
  frais_livraison: number
  zones_livraison: Zone[]
  delai_livraison: string
  est_verifiee: boolean
  /** null : la boutique n'a pas donné ses heures. */
  ouverte_maintenant: boolean | null
  /** null : pas encore assez d'avis. */
  note: number | null
  notes_nombre: number
}

export interface Choix { cle: string, libelle: string, prix: number, disponible: boolean }

export interface Produit {
  id: string
  nom: string
  description: string
  categorie: string
  prix: number
  photo: string
  choix: Choix[]
  epuise: boolean
  restant: number | null
  boutique: Boutique
}
export interface ProduitDetail extends Produit { ailleurs: Produit[] }
export interface PageProduits { elements: Produit[], total: number, page: number, par_page: number, approchant: boolean, medicament: boolean }
export interface Categorie { slug: string, nom: string, nombre: number, photo: string }

export type Mode = 'livraison' | 'retrait'
export type StatutCommande = 'recue' | 'prete' | 'en_livraison' | 'remise' | 'annulee'

export interface LigneChiffree {
  produit_id: string
  choix: string | null
  nom: string
  libelle_choix: string
  photo: string
  prix: number
  quantite: number
  probleme: string
}
export interface PartChiffree { boutique: Boutique, lignes: LigneChiffree[], mode: Mode, zone: string, produits: number, livraison: number, probleme: string }
export interface PanierChiffre {
  parts: PartChiffree[]
  disparus: string[]
  produits: number
  livraison: number
  total: number
  commandable: boolean
}

export interface LigneCommande {
  id: string
  produit_id: string | null
  cle_choix: string
  retiree: boolean
  nom: string
  choix: string
  prix_unitaire: number
  quantite: number
}
export interface PartCommande {
  id: string
  statut: StatutCommande
  motif: string
  mode: Mode
  zone: string
  note: number | null
  frais_livraison: number
  total_produits: number
  boutique: Pick<Boutique, 'nom' | 'slug' | 'quartier' | 'adresse' | 'horaires' | 'ouvre_a' | 'ferme_a' | 'jours_fermes' | 'delai_livraison'> & { telephone: string }
  lignes: LigneCommande[]
}
export interface Commande {
  reference: string
  cree_le: string
  nom: string
  mode: Mode
  adresse: string
  paiement: string
  parts: PartCommande[]
  total: number
}

export type StatutBoutique = 'en_attente' | 'ouverte' | 'suspendue' | 'refusee' | 'fermee'
export interface BoutiqueVendeur extends Boutique {
  telephone: string
  statut: StatutBoutique
  motif: string
  en_pause: boolean
  source: 'vendeur' | 'bibou'
  relecture: boolean
  a_preparer: number
}
export interface BoutiqueEquipe extends BoutiqueVendeur {
  cree_le: string
  nombre_produits: number
  rccm: string
  visitee_le: string | null
  controlee_par: string
  note_controle: string
}
export interface ChoixVendeur extends Choix { stock: number | null }
export interface ProduitVendeur {
  id: string
  nom: string
  description: string
  categorie: string
  prix: number
  stock: number | null
  photo: string
  choix: ChoixVendeur[]
  est_visible: boolean
  est_disponible: boolean
  motif_retrait: string
  est_relu: boolean
}
export interface ProduitEquipe extends ProduitVendeur {
  boutique_nom: string
  cree_le: string
  douteux: boolean
  signalements: Record<string, number>
}
export interface CommandeVendeur {
  id: string
  reference: string
  statut: StatutCommande
  cree_le: string
  nom: string
  telephone: string
  mode: Mode
  zone: string
  adresse: string
  paiement: string
  lignes: LigneCommande[]
  total_produits: number
  frais_livraison: number
  motif: string
}
export interface Ventes {
  mois: string
  aujourdhui: number
  total: number
  commandes: number
  livraison: number
  annulees: number
  mois_precedent: number
  produits: { nom: string, quantite: number, montant: number }[]
}

export interface CommandeEquipe {
  reference: string
  cree_le: string
  nom: string
  telephone: string
  adresse: string
  paiement: string
  parts: PartCommande[]
}
export interface Tableau {
  jours: number
  commandes: number
  boutiques: {
    boutique_id: string
    nom: string
    commandes: number
    en_cours: number
    remises: number
    annulees: number
    annulees_client: number
    montant: number
    note: number | null
  }[]
  oubliees: { reference: string, boutique_nom: string, boutique_telephone: string, cree_le: string }[]
}
