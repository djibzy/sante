/** Équipe et partenaires de la boutique (gestion, atelier, ateliers extérieurs). */
export type RoleMembre = 'gestion' | 'atelier' | 'partenaire'
export type MetierPartenaire = 'couture' | 'impression' | 'broderie' | 'autre'

export interface Membre {
  id: string
  nom: string
  telephone: string
  role: RoleMembre
  role_libelle: string
  metier: MetierPartenaire | null
  metier_libelle: string | null
  est_actif: boolean
  /** Pour la gestion : vide, tous les droits. */
  poste_id: string | null
  poste_nom: string | null
  commandes_confiees: number
}

export interface Equipe {
  reliee: boolean
  membres: Membre[]
}

/** Ce qu'un poste de l'équipe permet dans la gestion (vérifié par l'API à chaque appel). */
export type Autorisation =
  | 'commandes.voir' | 'commandes.traiter' | 'commandes.confier' | 'commandes.avis' | 'paiements'
  | 'clients' | 'catalogue' | 'livraisons' | 'chiffres' | 'equipe.membres' | 'equipe.postes'

export interface PosteEquipe {
  id: string
  nom: string
  description: string | null
  autorisations: Autorisation[]
  membres: number
}

export interface Postes {
  groupes: { titre: string, autorisations: { code: Autorisation, libelle: string }[] }[]
  postes: PosteEquipe[]
  mes_autorisations: Autorisation[]
}

export interface Moi {
  nom: string
  poste: string | null
  autorisations: Autorisation[]
  /** Propriétaire de la boutique : règle le numéro WhatsApp et le prix des logos. */
  proprietaire: boolean
}

export type SensAvis = 'favorable' | 'a_revoir' | 'defavorable'

export interface AvisEquipe {
  id: string
  auteur: string
  est_le_mien: boolean
  sens: SensAvis
  sens_libelle: string
  commentaire: string
  modifie_le: string
}

export const SENS_AVIS: { code: SensAvis, nom: string }[] = [
  { code: 'favorable', nom: 'Favorable' },
  { code: 'a_revoir', nom: 'À revoir' },
  { code: 'defavorable', nom: 'Défavorable' },
]

export const ROLES_MEMBRE: { code: RoleMembre, nom: string, aide: string }[] = [
  { code: 'gestion', nom: 'Gestion de la boutique', aide: 'Commandes, catalogue, équipe : tout l\'espace équipe.' },
  { code: 'atelier', nom: 'Atelier Bibou', aide: 'La file de fabrication, sans le téléphone des clients.' },
  { code: 'partenaire', nom: 'Partenaire', aide: 'Atelier de couture, imprimeur : seulement les commandes que vous lui confiez.' },
]

export const METIERS_PARTENAIRE: { code: MetierPartenaire, nom: string }[] = [
  { code: 'couture', nom: 'Atelier de couture' },
  { code: 'impression', nom: 'Impression' },
  { code: 'broderie', nom: 'Broderie' },
  { code: 'autre', nom: 'Autre' },
]

/** Ce que voit un partenaire d'une commande qui lui est confiée (ni téléphone, ni montant). */
export interface LignePartenaire {
  id: string
  libelle: string
  quantite: number
  personnalisation: string | null
  finition?: string | null // « fil doré, écriture cursive », choisis par le client
  logo: string | null // emplacement du logo (« dos »)
  en_tete?: import('~/types/catalogue').EnTete | null // papeterie : ce qui s'imprime en haut des feuilles
  numero_debut?: number | null
  numero_fin?: number | null
  creation?: import('~/utils/outils').Creation | null // le dessin à reproduire
}

export interface CommandePartenaire {
  reference: string
  client: string
  statut_libelle: string
  date_promise: string | null
  lignes: LignePartenaire[]
  bon_a_tirer?: boolean // épreuve validée : le PDF à imprimer est disponible
  ordres: import('~/types/atelier').Ordre[]
}
