export interface Boutique {
  id: string
  slug: string
  nom: string
  type: string
  description: string
  quartier: string
  adresse: string
  horaires: string
  latitude: number | null
  longitude: number | null
  photo: string
  livre: boolean
  retrait: boolean
  frais_livraison: number
  delai_livraison: string
  est_verifiee: boolean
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
export interface PageProduits { elements: Produit[], total: number, page: number, par_page: number }
export interface Categorie { slug: string, nom: string, nombre: number, photo: string }

export type Mode = 'livraison' | 'retrait'
export type StatutCommande = 'recue' | 'prete' | 'remise' | 'annulee'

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
export interface PartChiffree { boutique: Boutique, lignes: LigneChiffree[], produits: number, livraison: number, probleme: string }
export interface PanierChiffre {
  parts: PartChiffree[]
  disparus: string[]
  produits: number
  livraison: number
  total: number
  commandable: boolean
}

export interface LigneCommande { nom: string, choix: string, prix_unitaire: number, quantite: number }
export interface PartCommande {
  id: string
  statut: StatutCommande
  motif: string
  frais_livraison: number
  total_produits: number
  boutique: Pick<Boutique, 'nom' | 'slug' | 'quartier' | 'adresse' | 'horaires' | 'delai_livraison'> & { telephone: string }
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
  a_preparer: number
}
export interface BoutiqueEquipe extends BoutiqueVendeur { cree_le: string, nombre_produits: number }
export interface ProduitVendeur {
  id: string
  nom: string
  description: string
  categorie: string
  prix: number
  stock: number | null
  photo: string
  choix: Choix[]
  est_visible: boolean
  est_disponible: boolean
  motif_retrait: string
}
export interface ProduitEquipe extends ProduitVendeur { boutique_nom: string, cree_le: string }
export interface CommandeVendeur {
  id: string
  reference: string
  statut: StatutCommande
  cree_le: string
  nom: string
  telephone: string
  mode: Mode
  adresse: string
  paiement: string
  lignes: LigneCommande[]
  total_produits: number
  frais_livraison: number
  motif: string
}
