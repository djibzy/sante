export type Univers = 'tenues' | 'equipement' | 'campagnes' | 'papeterie'

// Prix dégressif : remise sur le prix de la pièce à partir d'une quantité du produit.
// Papeterie : ce qui s'imprime en haut des feuilles. Le prescripteur et son numéro d'inscription
// à l'Ordre (vérifié par l'équipe avant l'impression) ne servent qu'aux ordonnanciers.
export type TypeEnTete = 'structure' | 'prescripteur'
export interface EnTete {
  structure: string
  adresse: string | null
  telephone: string | null
  email: string | null
  prescripteur: string | null
  qualification: string | null
  numero_ordre: string | null
}

/** Un en-tête déjà commandé avec le compte, à reprendre ; prochain numéro par produit. */
export interface EnTeteGarde {
  en_tete: EnTete
  utilise_le: string
  prochains_numeros: Record<string, number>
}

export interface Palier {
  a_partir_de: number
  remise_pourcent: number
}

export interface Rayon {
  id: string
  slug: string
  nom: string
  description: string
  univers: Univers
  nombre_produits: number
}

export interface Metier {
  slug: string
  nom: string
  nombre_produits: number
}

export interface Couleur {
  nom: string
  hex: string | null
}

export interface Facette {
  valeur: string
  libelle: string
  nombre: number
  hex?: string | null
}

export interface Facettes {
  metiers: Facette[]
  genres: Facette[]
  couleurs: Facette[]
  tailles: Facette[]
  collections: Facette[]
}

export interface Image {
  url: string
  texte_alternatif: string
  couleur?: string | null // couleur de l'article sur la photo
}

export interface ProduitResume {
  id: string
  slug: string
  nom: string
  resume: string
  rayon_slug: string
  rayon_nom: string
  categorie_reglementaire: 'libre' | 'pharmaceutique'
  vendable_en_ligne: boolean
  personnalisable: boolean
  prix_public: number | null
  prix_pro: number | null
  prix_avant_promo: number | null
  promo_jusqu_au?: string | null // dernier jour du prix barré
  image: Image | null
  genre: 'femme' | 'homme' | 'mixte' | null
  metiers: string[]
  collection: string | null
  est_nouveau: boolean
  couleurs: Couleur[]
  tailles: string[]
  delai_jours: number
  fabrique_sur_commande: boolean
  note_moyenne: number | null
  nombre_avis: number
  est_essai?: boolean // produit d'essai, vu en mode aperçu par le propriétaire seul
  a_publier?: boolean // préparé, pas encore en ligne : vu en mode aperçu par le propriétaire seul
  prix_sur_demande?: boolean // sans prix : « Prix donné avant de commencer », en devis
  modeles_outil?: string[] // ce qu'il vend parmi les modèles des outils (utils/outils.ts)
}

export interface Variante {
  id: string
  sku: string
  libelle: string
  taille: string | null
  couleur: string | null
  couleur_hex: string | null
  prix: number | null
  disponibilite?: Disponibilite | null // vide : stock non tenu (fait à la demande…)
  restant?: number | null // pièces restantes, quand il en reste peu
}

/** Stock d'un article vendu tel quel : épuisé, il reste commandable avec son délai. */
export type Disponibilite = 'en_stock' | 'peu' | 'epuise'

/** Suggestions pendant la saisie d'une recherche. */
export interface Suggestions {
  produits: ProduitResume[]
  rayons: { slug: string, nom: string }[]
  total: number
}

export interface ProduitDetail extends ProduitResume {
  acompte_pourcent: number | null // fait à la demande : acompte non remboursable, en %
  acompte_toujours: boolean // sinon, seulement s'il est personnalisé
  paliers: Palier[]
  en_tete: TypeEnTete | null // papeterie : en-tête à saisir
  feuillets_numerotes: number | null // numéros imprimés par pièce (carnet de 50…)
  description: string
  manches: 'courtes' | 'longues' | null
  matiere: string
  entretien: string
  variantes: Variante[]
  images: Image[]
  disponibilite?: Disponibilite | null // article sans variante
  restant?: number | null
}

export interface PageProduits {
  elements: ProduitResume[]
  total: number
  page: number
  par_page: number
  facettes: Facettes
}
