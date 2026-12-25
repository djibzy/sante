/** Réponses de l'API Prestations (voir services/prestations/src/prestations/schemas.py). */

export interface Choix { code: string; libelle: string }

export interface ArticleOffre {
  code: string
  libelle: string
  pluriel: string
  famille: string
  libelle_famille: string
  note: string
}

export interface ServiceStudio {
  code: string
  libelle: string
  forme: 'mensuel' | 'projet'
  libelle_forme: string
  accroche: string
  inclus: string[]
}

export interface Offre {
  services: Choix[]
  articles: ArticleOffre[]
  types_structure: Choix[]
  studio: ServiceStudio[]
  canaux: Choix[]
  aucun_patient: string
}

/** Studio : ce que la structure dit de son besoin. */
export interface BesoinsStudio {
  canaux: string[]
  publications_par_mois: number | null
  echeance: string
}

export type StatutDemande = 'nouvelle' | 'en_discussion' | 'signee' | 'sans_suite'

export interface Demande {
  id: string
  reference: string
  service: string
  libelle_service: string
  du_studio: boolean
  statut: StatutDemande
  libelle_statut: string
  structure: string
  type_structure: string
  libelle_type: string
  contact: string
  telephone: string
  quartier: string
  volumes: Record<string, number>
  besoins: BesoinsStudio | null
  pieces_par_semaine: number
  collectes_par_semaine: number | null
  message: string
  notes_equipe: string
  contrat_reference: string | null
  projet_reference: string | null
  cree_le: string
  modifie_le: string
}

export interface PageDemandes { elements: Demande[]; total: number; nouvelles: number }

export type ModeTarif = 'piece' | 'kg'

export interface PartenaireResume {
  id: string
  nom: string
  type: 'blanchisserie' | 'pressing'
  est_interne: boolean
  contact: string
  telephone: string
  quartier: string
  delai_jours: number
  pesee_requise: boolean
  hygiene_verifiee: boolean
}

export interface Partenaire extends Omit<PartenaireResume, 'pesee_requise' | 'hygiene_verifiee'> {
  capacite_pieces_jour: number | null
  mode_tarif: ModeTarif
  tarifs: Record<string, number>
  tarif_kg: number | null
  hygiene_verifiee_le: string | null
  notes: string
  est_actif: boolean
  a_un_lien: boolean
  cree_le: string
}

export interface ContratResume {
  id: string
  reference: string
  structure: string
  type_structure: string
  contact: string
  telephone: string
  adresse: string
  jours_collecte: number[]
  libelle_jours: string
  delai_retour_jours: number
  position_carte: string
  partenaire: PartenaireResume | null
}

export type Formule = 'piece' | 'forfait'
export type StatutContrat = 'actif' | 'suspendu' | 'termine'

export interface Contrat extends ContratResume {
  messages_a_lire: number
  service: string
  statut: StatutContrat
  formule: Formule
  tarifs: Record<string, number>
  forfait_mensuel: number | null
  pieces_incluses: number | null
  prix_piece_supplementaire: number | null
  forfait_au_prorata: boolean
  cout_passage: number | null
  sms_actifs: boolean
  debut_le: string
  fin_le: string | null
  notes: string
  demande_reference: string | null
  cree_le: string
}

export type StatutCollecte = 'prevue' | 'enlevee' | 'chez_partenaire' | 'prete' | 'rendue' | 'annulee'

export type MomentSignature = 'enlevement' | 'retour'

export interface LigneCollecte {
  id: string
  article: string
  precision: string
  libelle: string
  quantite_enlevee: number
  quantite_rendue: number | null
  ecart: number | null
  a_regler: number
}

export interface Collecte {
  id: string
  reference: string
  statut: StatutCollecte
  libelle_statut: string
  prevue_le: string
  retour_prevu_le: string | null
  en_retard: boolean
  enlevee_le: string | null
  deposee_le: string | null
  prete_le: string | null
  rendue_le: string | null
  annulee_le: string | null
  sacs: number | null
  poids_kg: number | null
  remis_par: string
  recu_par: string
  observations: string
  observations_retour: string
  motif_annulation: string
  contrat: ContratResume
  partenaire: PartenaireResume | null
  lignes: LigneCollecte[]
  pieces_enlevees: number
  pieces_rendues: number | null
  pieces_manquantes: number | null
  pieces_a_regler: number
  signatures: MomentSignature[]
}

export interface PageCollectes { elements: Collecte[]; total: number }

export interface Passage {
  contrat: ContratResume
  collecte: Collecte | null
  au_calendrier: boolean
}

export interface PassageOublie { contrat: ContratResume; jour: string; libelle_jour: string }

export interface Tournee {
  jour: string
  libelle_jour: string
  ferie: string | null
  oublies: PassageOublie[]
  passages: Passage[]
  a_deposer: Collecte[]
  a_rendre: Collecte[]
}

export interface LigneReleve {
  article: string
  libelle: string
  prix_unitaire: number | null
  enlevees: number
  rendues: number
  manquantes: number
  montant: number
}

export interface SyntheseContrat {
  reference: string
  structure: string
  formule: Formule
  collectes: number
  pieces_rendues: number
  pieces_manquantes: number
  chiffre: number
  cout: number
  marge: number
  passages: number
  cout_tournee: number | null
  marge_nette: number | null
  jours_dus: number | null
  jours_du_mois: number
  facture: Facture | null
  cout_incomplet: boolean
  prix_manquants: boolean
}

export interface SynthesePartenaire {
  id: string
  nom: string
  mode_tarif: ModeTarif
  collectes: number
  pieces: number
  poids_kg: number
  cout: number
  cout_incomplet: boolean
}

export interface Synthese {
  mois: string
  libelle_mois: string
  contrats: SyntheseContrat[]
  partenaires: SynthesePartenaire[]
  chiffre: number
  cout: number
  marge: number
  cout_tournee: number | null
  marge_nette: number | null
  mois_fini: boolean
  pieces_rendues: number
  pieces_manquantes: number
  en_cours: number
}

/** Pastille d'un statut de collecte (classes de la charte). */
export function classeCollecte(statut: StatutCollecte, enRetard = false): string {
  if (enRetard) return 'pastille pastille-danger'
  return {
    prevue: 'pastille pastille-attente',
    enlevee: 'pastille',
    chez_partenaire: 'pastille',
    prete: 'pastille pastille-accent',
    rendue: 'pastille pastille-succes',
    annulee: 'pastille pastille-attente',
  }[statut]
}

// --- Messagerie du contrat ---------------------------------------------------------------------

export interface EntreeFil {
  id: string
  auteur: 'structure' | 'equipe'
  nom_auteur: string
  texte: string
  quand: string
  lu_le: string | null
  retire: boolean
  motif_retrait: string
}

export interface Fil {
  reference: string
  structure: string
  ouvert: boolean
  entrees: EntreeFil[]
  a_lire: number
}

/** Un lien secret vient d'être créé ; `sms_envoye` dit si le SMS part vraiment. */
export interface LienSecret {
  lien: string
  whatsapp: string
  sms_envoye: boolean
}

// --- Bons : message, pièces manquantes ------------------------------------------------------------

export interface EtatMessage {
  etat: 'aucun' | 'coupe' | 'non_branche' | 'en_attente' | 'envoye' | 'echec'
  texte: string
  whatsapp: string
}

export type IssueManquant = 'retrouvee' | 'remplacee' | 'remboursee'

export interface Reglement {
  id: string
  libelle_article: string
  issue: IssueManquant
  libelle_issue: string
  quantite: number
  montant: number | null
  note: string
  cree_le: string
}

// --- Factures -------------------------------------------------------------------------------------

export type EtatFacture = 'a_payer' | 'en_partie' | 'en_retard' | 'payee' | 'annulee'

export interface Paiement {
  id: string
  montant: number
  moyen: string
  libelle_moyen: string
  recu_le: string
  reference: string
  annule: boolean
  motif_annulation: string
}

/** La facture vue par la structure, depuis un lien. */
export interface FactureStructure {
  reference: string
  libelle_mois: string
  structure: string
  montant: number
  paye: number
  reste: number
  etat: EtatFacture
  libelle_etat: string
  echeance_le: string
}

export interface Facture extends FactureStructure {
  contrat_reference: string
  mois: string
  emise_le: string
  envoyee_le: string | null
  motif_annulation: string
  paiements: Paiement[]
}

export interface FacturesImpayees { factures: Facture[]; reste: number; en_retard: number }
export interface EnvoiFacture extends LienSecret { facture: Facture }
export interface EnvoiDuMois { envois: EnvoiFacture[]; deja_envoyees: number; refus: string[] }

export function classeFacture(etat: EtatFacture): string {
  return {
    a_payer: 'pastille',
    en_partie: 'pastille pastille-accent',
    en_retard: 'pastille pastille-danger',
    payee: 'pastille pastille-succes',
    annulee: 'pastille pastille-attente',
  }[etat]
}

// --- Pages ouvertes par un lien -------------------------------------------------------------------

export interface CollecteSuivi {
  reference: string
  libelle_statut: string
  prevue_le: string
  retour_prevu_le: string | null
  rendue_le: string | null
  en_retard: boolean
  pieces_enlevees: number
  pieces_rendues: number | null
  pieces_a_regler: number
  lignes: { libelle: string; enlevees: number; rendues: number | null; a_regler: number; reglements: string[] }[]
}

export interface Suivi {
  reference: string
  structure: string
  suspendu: boolean
  libelle_jours: string
  prochain_passage: string | null
  pieces_dehors: number
  collectes: CollecteSuivi[]
  factures: FactureStructure[]
  regle_pieces_perdues: string
}

export interface CollectePartenaire {
  reference: string
  marque: string
  deposee_le: string | null
  attendue_le: string | null
  prete: boolean
  sacs: number | null
  poids_kg: number | null
  observations: string
  lignes: { libelle: string; quantite: number }[]
}

export interface EspacePartenaire {
  nom: string
  collectes: CollectePartenaire[]
  mois: {
    mois: string
    libelle_mois: string
    collectes: number
    pieces: number
    poids_kg: number
    montant: number
    incomplet: boolean
  }[]
}

// --- Réglages, équipe, ce qui attend ---------------------------------------------------------------

export interface Reglages {
  coordonnees: string
  mentions_legales: string
  delai_paiement_jours: number
  cout_passage: number | null
  regle_pieces_perdues: string
  delai_piece_perdue_jours: number | null
  second_code_exige: boolean
  second_code_exige_par_le_serveur: boolean
  sms_branches: boolean
  telephones_equipe: number
}

export interface JourFerie { jour: string; nom: string; saisi: boolean }
export interface Membre { id: string; nom: string; telephone: string; role: 'prestations:admin' | 'prestations:terrain' }

export interface ATraiter {
  messages: { reference: string; structure: string; nombre: number }[]
  pieces_a_regler: number
  factures_en_retard: number
  reste_en_retard: number
  ouverture: { titre: string; fait: boolean; detail: string; lien: string }[]
}

// --- Projets du studio ------------------------------------------------------------------------------

export type StatutProjet = 'brouillon' | 'envoyee' | 'acceptee' | 'refusee' | 'termine'
export type StatutPublication = 'proposee' | 'a_revoir' | 'validee' | 'publiee'

export interface Publication {
  id: string
  prevue_le: string
  libelle_jour: string
  canal: string
  libelle_canal: string
  texte: string
  lien_visuel: string
  statut: StatutPublication
  libelle_statut: string
  remarque: string
  decidee_le: string | null
  decidee_par: string
  publiee_le: string | null
  version: string
}

export interface BilanStudio {
  mois: string
  libelle_mois: string
  publications: number
  abonnes: number | null
  messages_recus: number | null
  commentaire: string
}

export interface ProjetResume {
  reference: string
  structure: string
  libelle_service: string
  statut: StatutProjet
  libelle_statut: string
  montant: number
  forme: 'mensuel' | 'projet'
  libelle_forme: string
  a_valider: number
  a_revoir: number
}

export interface Projet extends ProjetResume {
  contact: string
  offre: string
  envoyee_le: string | null
  reponse_le: string | null
  reponse_par: string
  remarque: string
  aucun_patient: string
  publications: Publication[]
  bilans: BilanStudio[]
}

export interface ProjetEquipe extends Projet { telephone: string; demande_reference: string | null }

export function classeProjet(statut: StatutProjet): string {
  return {
    brouillon: 'pastille pastille-accent',
    envoyee: 'pastille',
    acceptee: 'pastille pastille-succes',
    refusee: 'pastille pastille-attente',
    termine: 'pastille pastille-attente',
  }[statut]
}

export function classePublication(statut: StatutPublication): string {
  return {
    proposee: 'pastille',
    a_revoir: 'pastille pastille-danger',
    validee: 'pastille pastille-succes',
    publiee: 'pastille pastille-attente',
  }[statut]
}
