import type { LignePanier } from '~/composables/usePanier'
import type { EnTete } from '~/types/catalogue'
import type { Creation } from '~/utils/outils'
import type { CouleurFil, Ecriture } from '~/utils/broderie'
import type { CleCarte } from '~/utils/cadeaux'

export type Statut =
  | 'devis_demande' | 'devis_envoye' | 'devis_refuse' | 'en_attente' | 'acompte_attendu'
  | 'confirmee' | 'en_preparation' | 'prete' | 'en_livraison' | 'livree' | 'annulee'

export type ModeLivraison = 'retrait' | 'livraison'

export interface Zone {
  id: string
  slug: string
  nom: string
  frais: number
  delai_jours: number
  payee_d_avance?: boolean // hors de Bamako : le colis part une fois payé
  precisions?: string // où et comment le colis arrive
}

/** La même zone, vue par l'équipe. */
export interface ZoneGestion extends Zone {
  payee_d_avance: boolean
  precisions: string
  position: number
  est_active: boolean
}

export interface LigneChiffree {
  produit_id: string
  a_la_demande: boolean // brodé, imprimé ou personnalisé : compte dans l'acompte
  variante_id: string | null
  produit_slug: string | null
  libelle: string
  quantite: number
  prix_unitaire: number | null
  montant: number
  personnalisation: string | null
  fil?: CouleurFil | null // couleur du fil ; vide : l'atelier choisit
  ecriture?: Ecriture | null
  couleur?: string | null
  couleur_hex?: string | null
  genre?: string | null
  image?: string | null // photo de l'article dans la couleur choisie
  logo?: string | null // jeton du logo du client, à broder ou imprimer
  emplacement_logo?: string | null
  prix_logo?: number | null // supplément du logo par pièce, compris dans le prix ; vide : à confirmer
  remise_quantite?: number // remise du palier de quantité atteint, en %, comprise dans le prix
  en_tete?: EnTete | null // papeterie : en-tête imprimé
  numero_debut?: number | null
  numero_fin?: number | null
  commandable: boolean
  motif: string | null
  essai?: boolean // produit d'essai (mode aperçu du propriétaire)
  creation?: Creation | null
  a_chiffrer?: boolean // prix donné avant de commencer : devis seulement
}

export interface Chiffrage {
  lignes: LigneChiffree[]
  sous_total: number
  frais_livraison: number
  livraison_offerte_des?: number | null // livraison offerte à partir de ce montant d'articles
  manque_livraison_offerte?: number | null // ce qu'il manque pour l'obtenir
  livraison_offerte?: boolean // frais de la zone offerts pour ce panier
  remise: number // code promo, sur les articles
  code_promo: string | null // code accepté
  libelle_promo: string | null
  code_refuse: string | null // pourquoi le code saisi ne s'applique pas
  carte_cadeau?: number // réglé par la carte cadeau saisie, compris dans le total
  carte_solde_apres?: number | null // ce qui restera sur la carte
  carte_refusee?: string | null // pourquoi la carte saisie ne s'applique pas
  total: number
  acompte: number // à régler une fois la commande confirmée, non remboursable
  date_estimee: string
  commandable: boolean
  devis_possible?: boolean
  a_chiffrer?: boolean // un article au moins n'a pas encore de prix
  essai?: boolean // panier d'essai : la commande est simulée, rien n'est envoyé
}

/** Le même numéro dans les autres commandes, pour l'équipe qui appelle le client. */
export interface ClientDeLaCommande {
  autres_commandes: number
  remises: number
  annulees: number
  depense: number
  client_depuis: string | null
  dernieres: { reference: string, cree_le: string, statut: Statut, statut_libelle: string, total: number }[]
}

/** « Commander à nouveau » : lignes prêtes pour le panier, et ce qui ne revient pas (raison). */
export interface ARecommander {
  lignes: LignePanier[]
  ecartes: string[]
}

export interface LigneCommande {
  id: string
  produit_id: string | null
  variante_id: string | null
  libelle: string
  sku: string | null
  quantite: number
  prix_unitaire: number
  montant: number
  personnalisation: string | null
  fil?: CouleurFil | null
  ecriture?: Ecriture | null
  logo?: string | null // logo du client (image lue par l'équipe seulement)
  emplacement_logo?: string | null
  en_tete?: EnTete | null // papeterie : en-tête imprimé
  numero_debut?: number | null
  numero_fin?: number | null
  creation?: Creation | null // dessin fait dans un outil du site
  a_chiffrer?: boolean // l'équipe doit encore donner son prix
}

export interface Evenement {
  statut: Statut
  libelle: string
  note: string
  cree_le: string
}

/** Papeterie : l'épreuve (aperçu de ce qui sera imprimé) à valider avant l'impression. */
export interface EpreuveVue {
  validee: boolean
  validee_le: string | null
  par: string | null // « client » ou « equipe »
  peut_valider: boolean
}

/** Commande offerte : à qui elle est remise, et la carte jointe. */
export interface Cadeau {
  destinataire: string
  telephone: string | null
  carte: CleCarte
  message: string
  signature: string
}

export interface Commande {
  reference: string
  statut: Statut
  statut_libelle: string
  est_devis: boolean
  cree_le: string
  nom_client: string
  telephone: string
  etablissement: string | null
  mode_livraison: ModeLivraison
  zone_nom: string | null
  adresse: string
  lignes: LigneCommande[]
  sous_total: number
  frais_livraison: number
  remise: number
  total: number
  montant_paye: number
  reste_a_payer: number
  acompte: number // articles faits à la demande, non remboursable
  acompte_restant: number
  acompte_garde: number // annulée par le client : acompte gardé
  du_au_client: number // payé au-delà de ce que la boutique garde : à rendre
  zone_payee_d_avance?: boolean
  zone_precisions?: string | null
  rembourse: number // déjà rendu au client (déduit du montant payé)
  code_promo: string | null
  date_promise: string | null
  devis_valable_jusqu_au: string | null
  devis_disponible: boolean
  facture: string | null
  livreur_nom: string | null
  livreur_telephone: string | null
  peut_annuler: boolean
  peut_accepter: boolean
  epreuve?: EpreuveVue | null // vide : rien à imprimer
  cadeau?: Cadeau | null
  historique: Evenement[]
}

export interface CommandeCreee {
  commande: Commande
  cle_suivi: string
}

export interface CommandeResume {
  reference: string
  statut: Statut
  statut_libelle: string
  est_devis: boolean
  cree_le: string
  nom_client: string
  telephone: string
  etablissement: string | null
  mode_livraison: ModeLivraison
  zone_nom: string | null
  total: number
  montant_paye: number
  du_au_client: number
  messages_a_lire: number // messages de l'autre partie pas encore lus
  nombre_articles: number
  date_promise: string | null
}

export interface PageCommandes {
  elements: CommandeResume[]
  total: number
  page: number
  par_page: number
}

export interface Paiement {
  id: string
  montant: number
  moyen: 'especes' | 'orange_money' | 'moov_money' | 'mobile_money' | 'virement' | 'cheque' | 'carte_cadeau'
  reference: string | null
  encaisse_par: string | null // vide : payé en ligne par le client
  encaisse_le: string
}

export interface Remboursement {
  id: string
  montant: number
  moyen: Paiement['moyen']
  reference: string | null
  motif: string
  rembourse_par: string | null
  rembourse_le: string
}

export interface CommandeGestion extends Commande {
  id: string
  client_id: string | null
  email: string | null
  note_client: string
  tarif_professionnel: boolean
  devis_emis_le: string | null
  paiements: Paiement[]
  remboursements: Remboursement[]
  historique_complet: (Evenement & { visible_client: boolean })[]
  passages_possibles: Statut[]
  confiee_a?: { id: string, nom: string, libelle: string } | null // partenaire ou membre de l'équipe
  // Ordonnanciers : numéros d'inscription à l'Ordre à vérifier avant la fabrication, et ceux vérifiés.
  ordres_a_verifier?: { prescripteur: string, numero_ordre: string }[]
  ordres_verifies?: { saisi: string, source: string, nom: string, le: string }[]
}

/** Couleur de pastille : ce qui attend l'équipe, ce qui avance, ce qui est terminé. */
export function classeStatut(statut: Statut): string {
  if (statut === 'en_attente' || statut === 'devis_demande') return 'pastille pastille-accent'
  if (statut === 'acompte_attendu') return 'pastille pastille-attente'
  if (statut === 'livree') return 'pastille pastille-succes'
  if (statut === 'annulee' || statut === 'devis_refuse') return 'pastille pastille-danger'
  return 'pastille'
}

export interface Livreur {
  id: string
  nom: string
  telephone: string
  est_actif: boolean
}

export interface ArretLivraison {
  reference: string
  statut: Statut
  client: string // à qui remettre la commande
  telephone: string
  offert_par: string | null // cadeau : l'acheteur
  telephone_acheteur: string | null
  zone_nom: string | null
  adresse: string
  reste_a_payer: number
  nombre_articles: number
  date_promise: string | null
  livreur_id: string | null
  livreur_nom: string | null
}

/** Une ligne du fil d'une commande : message, proposition, étape, paiement ou remboursement. */
export interface EntreeFil {
  type: 'message' | 'proposition' | 'etape' | 'paiement' | 'remboursement'
  quand: string
  id: string | null
  auteur: 'client' | 'equipe' | null
  nom_auteur: string // membre de l'équipe ; vide côté client
  texte: string
  image: boolean
  etat: 'en_attente' | 'acceptee' | 'refusee' | 'annulee' | null
  libelle_etat: string
  repondue_le: string | null
  lu_le: string | null
  retire: boolean
  motif_retrait: string
  libelle: string
  note: string
  interne: boolean
  montant: number | null
}

export interface Fil {
  reference: string
  ouvert: boolean
  entrees: EntreeFil[]
  a_lire: number
  propositions_en_attente: number
}
