// Ce que rend l'API Campagnes (services/campagnes/src/campagnes/vues.py), champ pour champ.

export type Role = 'proprietaire' | 'direction' | 'responsable_benevoles' | 'benevole' | 'partenaire'
export type Cycle = 'brouillon' | 'pret' | 'en_cours' | 'en_pause' | 'cloturee' | 'archivee'
export type StatutDemande = 'en_attente' | 'approuvee' | 'refusee'
/** Un nombre d'au moins 5, « moins de 5 », ou rien (non mesuré). */
export type Comptage = number | 'moins de 5' | null

export interface Choix { cle: string; libelle: string }

/** Ce qu'un bénévole propose pour sa fiche en demandant son espace. */
export interface FicheProposee { prenom: string; nom: string; zone: string; disponibilites: string[] }

/** La fiche de l'annuaire qui porte le numéro du compte demandeur. */
export interface FicheTrouvee {
  id: string
  prenom: string
  nom: string
  zone: string
  equipe: string
  statut_demande: StatutDemande
  libelle_statut: string
}

export interface Demande {
  id: string
  compte_id?: string
  nom: string
  type: 'equipe' | 'benevole' | 'partenaire'
  libelle_type: string
  localite: string
  campagne: { reference: string; nom: string } | null
  fiche: FicheProposee | null
  majorite_declaree: boolean
  charte_version: string
  /** Pour qui examine : le numéro du compte, et la fiche de l'annuaire qui le porte. */
  telephone?: string
  fiche_trouvee?: FicheTrouvee | null
  statut: StatutDemande
  libelle_statut: string
  revision: number
  tentative: number
  envoyee_le: string
  modifiee_le: string
  accord: { notice_version: string; notice_empreinte: string; le: string | null }
  decidee_le: string | null
  note_decision: string
}

/** Les espaces de travail d'une campagne (décision D80). */
export type Espace = 'cadrage' | 'publications' | 'benevoles' | 'budget' | 'resultats'

export interface Moi {
  /** Mon compte : sert à reconnaître ma propre demande dans la file d'examen. */
  compte_id: string
  nom: string
  role: Role | null
  libelle_role: string
  toutes_campagnes: boolean
  campagnes: string[]
  gere_les_acces: boolean
  /** Les espaces qui s'ouvrent à moi dans une campagne : tous, ou ceux qu'on m'a donnés. */
  espaces: Espace[]
  /** Membre de l'équipe lié à sa propre fiche : il a aussi l'espace du bénévole. */
  casquette_benevole: boolean
  editeur_annuaire: boolean
  annuaire_sans_editeur: boolean | null
  demande: Demande | null
  avertissement: string
  /** La session a été ouverte avec le second code de connexion. */
  second_facteur: boolean
  /** L'installation l'exige pour mon rôle et ma session ne l'a pas : mes écrans sont fermés. */
  second_facteur_manquant: boolean
}

export interface Notice {
  version: string
  titre: string
  paragraphes: string[]
  texte_accord: string
  a_valider: boolean
  empreinte: string
}

export interface Charte {
  version: string
  titre: string
  engagements: string[]
  texte_accord: string
  texte_majorite: string
  a_valider: boolean
  empreinte: string
}

export interface CampagneOuverte {
  reference: string
  nom: string
  identite: IdentiteCampagne
  commune: string
  debut_le: string | null
  fin_le: string | null
}

export interface MaDemande {
  notice: Notice
  charte: Charte
  /** Le numéro de mon compte : celui que la direction rappellera. */
  telephone: string
  campagnes_ouvertes: CampagneOuverte[]
  demande: Demande | null
  peut_demander: boolean
  motif: string
}

export interface PageDemandes { demandes: Demande[]; suivant: string | null; en_attente: number }
export interface PageMembres { membres: Membre[]; suivant: string | null }
export interface DecisionsEnLot { acceptees: string[]; refus: { id: string; nom: string; motif: string }[] }

/** Ce que Campagnes garde sur moi, avant que je ne décide de l'effacer. */
export interface EtatOubli {
  possible: boolean
  motif: string
  garde: { demande: boolean; acces: boolean; fiche: boolean; missions: number; signalements: number; messages?: number; propositions?: number; evenements?: number }
}

export interface BilanImport {
  creees: number
  doublons: number[]
  erreurs: { ligne: number; message: string }[]
  total: number
}

export interface Membre {
  id: string
  nom: string
  role: Exclude<Role, 'proprietaire'>
  libelle_role: string
  toutes_campagnes: boolean
  campagnes: string[]
  structure: { id: string; nom: string } | null
  profil_id: string | null
  /** Direction limitée à ces espaces ; vide : tous. */
  espaces: Espace[]
  statut: 'actif' | 'retire'
  expire_le: string | null
  expire: boolean
}

export interface Editeur { defini: boolean; nom: string; moi: boolean }
export interface CoordonneesNotice { responsable: string; contact: string; a_valider: boolean }

/** Ce qu'une décision accorde : un rôle, des campagnes, et le rattachement qui va avec. */
export interface Habilitation {
  role: Exclude<Role, 'proprietaire'>
  toutes_campagnes: boolean
  campagnes: string[]
  structure_id: string | null
  profil_id: string | null
  expire_le: string | null
  espaces: Espace[]
}

export interface NouvelleFiche { prenom: string; nom: string; telephone: string; zone: string }

export interface Structure {
  id: string
  nom: string
  type: string
  region: string
  commune: string
  contact_nom: string
  contact_canal: string
  /** La direction des campagnes de cette organisation publie après l'accord du propriétaire. */
  validation_proprietaire: boolean
  revision: number
}

/** Ce qui fait reconnaître une campagne : son slogan, sa couleur, et si elle a un logo. */
export interface IdentiteCampagne {
  slogan: string
  /** « #b01e2d » ; vide : la couleur de l'organisation. */
  couleur: string
  /** « #BougeonsEnsemble » ; vide : aucun. */
  mot_diese?: string
  /** Le logo se lit par /api/v1/campagnes/{reference}/logo (voir LogoCampagne). */
  logo: boolean
}

export interface CampagneResume {
  reference: string
  nom: string
  theme: string
  identite: IdentiteCampagne
  mode: 'physique' | 'digitale' | 'mixte'
  cycle: Cycle
  libelle_cycle: string
  debut_le: string | null
  fin_le: string | null
  region: string
  commune: string
  ouverte: boolean
  /** Missions, relevés et accès des bénévoles effacés à la fin de la conservation. */
  nominatif_efface_le: string | null
  revision: number
}

export interface Prerequis {
  controles: { cle: string; libelle: string; ok: boolean }[]
  pret: boolean
  manquants: string[]
}

export interface Campagne extends CampagneResume {
  structure: { id: string; nom: string } | null
  lieux: string
  public: string
  taille_audience: number | null
  langues: string
  objectif: string
  changement: string
  canaux: string[]
  /** L'analyse de départ, et d'où on la tient. */
  constat: string
  sources_constat: string
  /** L'évaluation : ce que l'on retient, ce que l'on fera ensuite. */
  lecons: string
  suites: string
  evaluee_le: string | null
  evaluable: boolean
  relecture_clinique_requise: boolean
  conservation_jusqu_au: string | null
  conservation_fixee: string | null
  // Pilotage seulement.
  validation_medicale?: boolean
  validation_direction?: boolean
  validation_structure?: boolean
  relecteur_clinique?: string
  reference_validations?: string
  portail_partenaire?: boolean
  objectif_partenaire?: string
  recrutement_ouvert?: boolean
  logo_id?: string | null
  /** Qui signe les attestations des bénévoles, et à quel titre. */
  signataire_nom?: string
  signataire_fonction?: string
  /** Quand l'attestation se débloque (jours de participation) et s'ouvre au téléchargement. */
  attestation?: RegleAttestation
  /** Campagne rémunérée : ses bénévoles se choisissent d'abord parmi ceux qui ont le plus de points. */
  remuneree?: boolean
  prerequis?: Prerequis
}

export type OuvertureAttestation = 'automatique' | 'fin' | 'manuelle'

export interface RegleAttestation {
  jours_requis: number
  ouverture: OuvertureAttestation
  libelle_ouverture: string
  /** En ouverture manuelle : depuis quand les téléchargements sont ouverts. */
  ouverte_le: string | null
  /** Du premier au dernier jour inclus ; vide sans les dates. */
  jours_campagne: number | null
}

export interface BenevolePrioritaire {
  id: string
  prenom: string
  nom: string
  telephone: string
  zone: string
  /** Points gagnés dans toutes les campagnes. */
  points: number
  dans_la_campagne: boolean
}

export interface Prioritaires {
  remuneree: boolean
  benevoles: BenevolePrioritaire[]
  regle: string
}

/** Ce que montre la vérification publique d'une attestation (page /verifier). */
export interface AttestationVerifiee {
  numero: string
  emetteur: string
  /** Prénom et initiale du nom ; vide une fois la fiche effacée. */
  titulaire: string
  campagne: string
  reference: string
  periode: string
  commune: string
  emise_le: string
  identite: { couleur: string; slogan: string }
  nom_efface: boolean
}

export type NatureActivite = 'terrain' | 'formation' | 'creation' | 'direct'

export interface Activite {
  id: string
  titre: string
  nature: NatureActivite
  libelle_nature: string
  jour: string | null
  heure_debut: string | null
  heure_fin: string | null
  lieu: string
  responsable: string
  prevu: number | null
  /** Bénévoles qui peuvent s'inscrire d'eux-mêmes ; vide : l'équipe confie les missions. */
  places: number | null
  /** Ce que l'on y fera, lu dans le catalogue des missions. */
  description: string
  observe: Comptage
  preuve: string
  statut: 'a_preparer' | 'confirmee' | 'realisee' | 'reportee' | 'annulee'
  libelle_statut: string
  partage_partenaire: boolean
  /** La préparation du lieu : son accord, le matériel, le repli. */
  autorisation: 'sans_objet' | 'a_demander' | 'demandee' | 'obtenue'
  libelle_autorisation: string
  materiel: string
  secours: string
  revision: number
}

export interface Contenu {
  id: string
  titre: string
  format: string
  canal: string
  statut: 'idee' | 'script' | 'a_valider' | 'pret' | 'publie'
  libelle_statut: string
  texte_publication: string
  /** Mots-clés et mots-dièse publiés avec le texte : ils font partie de la version validée. */
  mots_cles: string
  lien: string
  /** Le calendrier des publications : le jour prévu, puis le jour de diffusion. */
  prevu_le: string | null
  publie_le: string | null
  /** Le jour où les bénévoles l'ont reçu, si une mission l'a diffusé. */
  diffuse_le: string | null
  /** Auprès de qui le message a été essayé, et ce qui a changé. */
  pretest: string
  valide_direction: boolean
  valide_medical: boolean
  relecteur: string
  reference: string
  version: number
  version_approuvee: number | null
  approuve: boolean
  approuve_le: string | null
  revision: number
}

export interface Profil {
  id: string
  prenom: string
  nom: string
  telephone: string
  zone: string
  equipe: string
  disponibilites: string[]
  role: string
  statut_demande: StatutDemande
  libelle_statut: string
  revision: number
}

export interface PageProfils {
  profils: Profil[]
  suivant: string | null
  total: number | null
  plafond: number
  editeur: boolean
}

export type StatutMission = 'proposee' | 'acceptee' | 'briefee' | 'realisee' | 'annulee'

export interface Affectation {
  id: string
  profil_id: string
  genre: 'physique' | 'digitale'
  activite_id: string | null
  plan_id: string | null
  offre_id: string | null
  titre: string
  jour: string | null
  heure_debut: string | null
  heure_fin: string | null
  referent: string
  statut: StatutMission
  libelle_statut: string
  presence: 'a_confirmer' | 'present' | 'absent'
  libelle_presence: string
  heures: number | null
  reponse: '' | 'acceptee' | 'refusee'
  repondu_le: string | null
  revision: number
  benevole?: string
}

export interface PageAffectations { affectations: Affectation[]; suivant: string | null }

export interface Offre {
  id: string
  titre: string
  reseau: string
  nom_reseau: string
  format: string
  nom_format: string
  consignes: string
  lien_ressource: string
  texte_publication: string
  mots_cles: string
  /** La légende faite pour ce réseau (le texte à publier, s'il n'y en a pas). */
  legende?: string
  /** Les comptes publics à identifier sur ce réseau (« @MinSanteMali »). */
  comptes?: string[]
  mesures: Choix[]
  lien_possible: boolean
  // Coordination.
  contenu_id?: string
  contenu_version?: number
  contenu_titre?: string
  contenu_valide?: boolean
  // Bénévole.
  choisie?: boolean
  mission_id?: string | null
  /** La vidéo, le visuel ou le son à publier, remis avec le texte validé. */
  /** La version faite pour le réseau et le format de cette offre (ou, à défaut, toutes). */
  supports?: SupportMission[]
  /** Les publications du dossier pour ce réseau et ce format, dans l'ordre (D53). */
  publications?: PublicationRemise[]
  /** Ce qui vaut pour tout le réseau (« Quand quelqu'un répond à votre statut… »). */
  consignes_reseau?: string
  /** Les réseaux d'un même texte portent le même groupe : une seule mission à l'écran. */
  groupe?: number
  /** Un support au moins est fait pour ce réseau (ou pour tous) ; sinon l'écran dit lesquels le sont. */
  fait_pour_le_reseau?: boolean
  /** Le lien de la page où la structure a déjà publié (chaîne WhatsApp, page Facebook), pour la légende. */
  lien_page?: string
  /** Le compte TikTok de la structure : sur le statut WhatsApp et dans les relais. */
  lien_tiktok?: string
}

/** Un fichier remis avec le texte d'une mission ; une vidéo montre sa miniature. */
export interface SupportMission {
  id: string
  nom: string
  type_mime: string
  taille: number
  /** Dimensions du visuel ou de la vidéo, quand elles sont connues. */
  largeur?: number | null
  hauteur?: number | null
  cibles: string[]
  libelles_cibles: string[]
  miniature: { id: string; nom: string; taille: number } | null
}

export interface Plan {
  id: string
  jour: string
  /** Dernier jour d'une mission de longue durée ; vide : un seul jour. */
  fin: string | null
  longue_duree: boolean
  auteur_role: string
  libelle_auteur: string
  valide_le: string | null
  mode_choix: 'unique' | 'multiple'
  max_choix: number
  statut: 'brouillon' | 'a_valider' | 'publie' | 'ferme'
  libelle_statut: string
  // Programmation : vides, le plan ouvre dès sa publication et ne prend plus de choix à 22 h son
  // dernier jour. `fermeture` est l'heure qui s'applique : celle choisie, sinon cette règle.
  ouvre_le: string | null
  ferme_le: string | null
  fermeture: string
  // Vide : les preuves sont acceptées jusqu'au lendemain du dernier jour, à 10 h.
  rapports_choisis: string | null
  rapports_jusquau: string
  rapports_ouverts: boolean
  etat: 'brouillon' | 'a_valider' | 'programme' | 'ouvert' | 'ferme'
  libelle_etat: string
  revision: number
  offres: Offre[]
  // Bénévole.
  ouvert?: boolean
  restants?: number
}

export interface Objectif {
  reseau: string
  format: string
  mesure: string
  cible: number | null
  source: 'hypothese' | 'approuve'
}

/** Somme de comptages : exacte seulement si aucune part n'est « moins de 5 » ou absente. */
export interface Cumul {
  valeur: number | null
  minimum_connu: number
  petits: number
  non_mesures: number
  parts: number
  exact: boolean
  affichage: string
}

export interface LigneSynthese {
  reseau: string
  nom_reseau: string
  format: string
  nom_format: string
  mesure: string
  libelle: string
  declare: Cumul
  relu: Cumul
  cible: number | null
  source_cible: 'hypothese' | 'approuve' | null
}

export interface Synthese {
  missions: {
    choisies: number
    annulees: number
    declarees: number
    a_relire: number
    relues: number
    non_retenues: number
  }
  lignes: LigneSynthese[]
  petit_nombre: string
  avertissement: string
}

export interface ContenuValide {
  id: string; titre: string; version: number; texte: string; prevu_le: string | null; lien: string
  /** Le kit déjà validé : une légende par réseau, les comptes à identifier (« tous » ou un réseau). */
  legendes?: Record<string, string>
  comptes?: Record<string, string[]>
  /** Le lien du compte de la structure, réseau par réseau. */
  liens_comptes?: Record<string, string>
  relecteur?: string
}

/** Ce que le serveur lit d'un fichier avant l'envoi : sa forme et les réseaux qui l'acceptent. */
export interface AnalyseFichierKit {
  chemin: string
  forme: string | null
  libelle_forme: string
  compatibles: string[]
  cibles: string[]
  /** Une image nommée « couverture » ou « miniature » : l'image d'aperçu d'une vidéo. */
  couverture?: boolean
}

/** Une publication lue dans le fichier des légendes d'un dossier du jour (D53). */
export interface PublicationDossier {
  cible: string
  libelle_cible: string
  titre: string
  /** Les noms des fichiers, dans l'ordre. */
  fichiers: string[]
  texte: string
  notes: string[]
}

export interface LectureDossier {
  titre: string
  publications: PublicationDossier[]
  consignes: Record<string, string>
  non_classes: string[]
  /** Les fichiers réservés à la coordination (« À FAIRE VALIDER ») : jamais envoyés. */
  reserves: string[]
  a_noter: string
}

/** Une publication du dossier telle que le bénévole la reçoit : ses fichiers sont remis. */
export interface PublicationRemise {
  titre: string
  texte: string
  notes: string[]
  fichiers: SupportMission[]
}

export interface TableauDigital {
  pilotage: boolean
  plans: Plan[]
  contenus_valides?: ContenuValide[]
  objectifs?: Objectif[]
  synthese?: Synthese
}

export interface Releve {
  id: string
  affectation_id: string
  publie_le: string
  observe_le: string
  lien_publication: string
  mesures: Record<string, Comptage>
  compte_rendu: string
  /** Une capture d'écran est jointe : elle se lit par l'API, jamais par une adresse publique. */
  capture: boolean
  statut: 'soumis' | 'relu' | 'rejete'
  libelle_statut: string
  motif_revue: string
  libelle_motif: string
  revision: number
  soumis_le: string
  relu_le: string | null
  // Coordination.
  approuve?: { mesures: Record<string, Comptage> } | null
  benevole?: string
  titre?: string
  jour?: string
  nom_reseau?: string
  nom_format?: string
  mission_annulee?: boolean
}

export interface PageReleves { releves: Releve[]; suivant: string | null }

export interface Mission {
  id: string
  campagne: string
  nom_campagne: string
  titre: string
  nature: NatureActivite
  libelle_nature: string
  jour: string | null
  heure_debut: string | null
  heure_fin: string | null
  lieu: string
  referent: string
  statut: StatutMission
  libelle_statut: string
  libelle_presence: string
  reponse: '' | 'acceptee' | 'refusee'
  peut_repondre: boolean
  revision: number
}

export interface EspaceBenevole {
  profil: {
    prenom: string
    nom: string
    telephone: string
    zone: string
    equipe: string
    disponibilites: Choix[]
    role: string
  }
  campagnes: { reference: string; nom: string; ouverte: boolean; identite: IdentiteCampagne }[]
  missions: Mission[]
  a_prendre: ActiviteAPrendre[]
  avertissement: string
}

/** Une activité de terrain qui cherche encore des bénévoles. */
export interface ActiviteAPrendre {
  id: string
  campagne: string
  nom_campagne: string
  titre: string
  libelle_nature: string
  jour: string
  heure_debut: string | null
  heure_fin: string | null
  lieu: string
  referent: string
  libres: number
}

export interface MissionDigitale {
  id: string
  plan_id: string
  offre_id: string
  titre: string
  jour: string
  statut: StatutMission
  libelle_statut: string
  nom_reseau: string
  nom_format: string
  mesures: Choix[]
  lien_possible: boolean
  rapports_jusquau: string
  rapports_ouverts: boolean
  releve: Releve | null
}

export interface EspaceDigital {
  campagnes: {
    reference: string
    nom: string
    identite: IdentiteCampagne
    ouverte: boolean
    en_pause: boolean
    plans: Plan[]
    missions: MissionDigitale[]
  }[]
  /** Premier jour montré ; rien : toute la campagne. */
  depuis: string | null
  plus_anciennes: boolean
  petit_nombre: string
  avertissement: string
}

export interface EspacePartenaire {
  structure: string
  campagnes: {
    reference: string
    nom: string
    theme: string
    identite: IdentiteCampagne
    libelle_cycle: string
    debut_le: string | null
    fin_le: string | null
    commune: string
    objectif_partenaire: string
    relecture_clinique_requise: boolean
    ouverte: boolean
    activites: {
      titre: string
      jour: string | null
      heure_debut: string | null
      heure_fin: string | null
      lieu: string
      prevu: number | null
      observe: Comptage
      libelle_statut: string
    }[]
    digital: { nom_reseau: string; nom_format: string; libelle: string; relu: Cumul }[]
    /** Les indicateurs que la direction partage : leur définition et leur total. */
    indicateurs: { code: string; libelle: string; definition: string; cible: number | null; total: string; atteint: number | null }[]
    /** Ce que la structure apporte et ce qui lui est dû : sa ligne, jamais celle d'une autre. */
    partenariats: {
      id: string
      revision: number
      reponse_attendue: boolean
      montant_demande: number | null
      libelle_nature: string
      objet: string
      montant_promis: number | null
      montant_recu: number | null
      libelle_statut: string
      contrepartie: string
      contrepartie_rendue: boolean
    }[]
    fichiers: FichierRemis[]
  }[]
  note: string
}

/** Les activités d'une nature : combien, combien tenues, combien de participations. */
export interface BilanActivites {
  nombre: number
  realisees: number
  annulees: number
  participations_prevues: number
  participations_observees: Cumul
}

/** L'avis des bénévoles : des totaux, lisibles à partir de cinq réponses. */
export interface BilanAvis {
  reponses: number | null
  affichage: string
  questions: { cle: string; libelle: string; favorables: number }[]
}

export interface Bilan {
  campagne: CampagneResume
  /** Les séances avec le public. */
  activites: BilanActivites
  // Rien (null) dans un bilan figé avant que ces rubriques n'existent.
  formations: (BilanActivites & { benevoles_formes: number }) | null
  directs: BilanActivites | null
  /** Absent d'un bilan figé avant que la création de contenu ne soit comptée. */
  creations?: BilanActivites | null
  contenus: { nombre: number; prets: number; publies: number } | null
  avis: BilanAvis | null
  /** Le tableau des indicateurs, figé avec le bilan quand les données nominatives s'effacent. */
  indicateurs?: Omit<TableauIndicateurs, 'fige' | 'niveaux' | 'calculs'> | null
  missions: Record<'physique' | 'digitale', { statut: StatutMission; libelle: string; nombre: number }[]>
  benevoles_mobilises: number
  heures_declarees: number
  digital: Synthese
  lecture: string
  /** Bilan figé juste avant l'effacement des données nominatives ; sinon rien. */
  fige_le: string | null
}

export interface Referentiel {
  modes: string[]
  cycles: Choix[]
  statuts_activite: Choix[]
  statuts_contenu: Choix[]
  disponibilites: Choix[]
  statuts_mission: Choix[]
  presences: Choix[]
  types_demande: Choix[]
  roles: Choix[]
  motifs_revue: Choix[]
  formats: Record<string, string>
  mesures: Record<string, string>
  reseaux: { cle: string; nom: string; formats: Record<string, string[]> }[]
  petit_nombre: string
  avertissement: string
}

// --- Engagements du bénévole, signalements --------------------------------------------------------

/** Où en est le bénévole vers son attestation, et le mot qui l'encourage. */
export interface ProgressionAttestation {
  jours_faits: number
  jours_requis: number
  jours_campagne: number | null
  seuil_atteint: boolean
  ouverte: boolean
  telechargeable: boolean
  ouverture: OuvertureAttestation
  message: string
  /** Pourquoi aller au bout : la priorité sur les campagnes rémunérées. */
  priorite: string
  points: number
  points_cumules: number
}

export interface EngagementCampagne {
  reference: string
  nom: string
  /** Téléchargeable maintenant : seuil atteint et téléchargements ouverts. */
  attestable: boolean
  progression: ProgressionAttestation
  /** Ce que la coordination a consigné, une ligne par nature d'engagement tenu. */
  participation: string[]
  avis_ouvert: boolean
  avis_donne: boolean
  /** Campagne clôturée, archivée ou passé son dernier jour : l'attestation est mise en avant. */
  terminee: boolean
  /** Dernier jour pour télécharger l'attestation : ensuite, les missions sont effacées. */
  conservation_jusqu_au: string | null
}

export interface Engagements {
  campagnes: EngagementCampagne[]
  questions: Choix[]
  notes: { note: number; libelle: string }[]
}

export interface Signalement {
  id: string
  campagne: string
  nom_campagne: string
  nature: string
  libelle_nature: string
  message: string
  /** Le titre de l'activité où le problème s'est produit, s'il a été précisé. */
  activite: string
  statut: 'ouvert' | 'en_cours' | 'clos'
  libelle_statut: string
  reponse: string
  envoye_le: string
  traite_le: string | null
  revision: number
  /** Pour le pilotage seulement. */
  auteur?: string
}

export interface MesSignalements {
  signalements: Signalement[]
  natures: Choix[]
  urgence: string
  lecteurs: string
  avertissement: string
}

export interface PageSignalements { signalements: Signalement[]; suivant: string | null; a_traiter: number }

export interface ResultatEquipe { creees: number; deja: number }
export interface ResultatPresences { enregistrees: number; conflits: string[] }

// --- Pilotage : plan d'action, risques, indicateurs --------------------------------------------------

export interface Action {
  id: string
  position: number
  titre: string
  phase: string
  libelle_phase: string
  responsable: string
  echeance: string | null
  statut: 'a_faire' | 'en_cours' | 'faite' | 'bloquee' | 'abandonnee'
  libelle_statut: string
  depend_de: string | null
  /** Le titre de l'action qui doit être faite avant celle-ci. */
  attend: string
  preuve: string
  blocage: string
  en_retard: boolean
  revision: number
}

export interface PlanAction { actions: Action[]; phases: Choix[]; statuts: Choix[]; avertissement: string }

export interface Risque {
  id: string
  titre: string
  probabilite: string
  libelle_probabilite: string
  gravite: string
  libelle_gravite: string
  parade: string
  responsable: string
  statut: 'ouvert' | 'surveille' | 'clos'
  libelle_statut: string
  revision: number
}

export interface Risques { risques: Risque[]; niveaux: Choix[]; statuts: Choix[] }

/** Une valeur telle qu'elle peut se dire : « 45 », « au moins 45 », « moins de 5 », « – ». */
export interface Cellule { valeur: number | null; affichage: string }

export interface Indicateur {
  id: string
  code: string
  libelle: string
  definition: string
  source: string
  niveau: string
  libelle_niveau: string
  /** Vide : saisi chaque semaine. Sinon, la clé du calcul. */
  calcul: string
  libelle_calcul: string
  cumul: 'somme' | 'dernier'
  personnes: boolean
  cible: number | null
  partage_partenaire: boolean
  revision: number
  /** Par numéro de semaine (« 0 » : avant le début). */
  valeurs: Record<string, Cellule>
  total: Cellule
  sans_date: number
  atteint: number | null
}

export interface Semaine { numero: number; libelle: string; debut: string; fin: string; apres: boolean }

export interface TableauIndicateurs {
  semaines: Semaine[]
  semaine_en_cours: number | null
  indicateurs: Indicateur[]
  petit_nombre: string
  regle: string
  /** Figé avec le bilan : les données nominatives de la campagne sont effacées. */
  fige: boolean
  niveaux: Choix[]
  calculs: Choix[]
}

/** Le point du jour : ce qui est en retard, bloqué ou attend une décision. */
/** Chacun n'en reçoit que les lignes de ses espaces. */
export interface PointDuJour {
  actions?: { nombre: number; faites: number; en_retard: Action[]; nombre_en_retard: number; bloquees: Action[] }
  activites?: { a_preparer: Activite[]; sans_autorisation: Activite[] }
  contenus?: { a_valider: number; en_retard: number }
  signalements?: number
  demandes?: number
  releves?: number
  risques?: number
  moyens?: { partenaires_a_relancer: number; contreparties_dues: number; postes_depasses: number }
}

/** Une journée mondiale : `jour` est vide pour une semaine ou un mois ; `prochaine` sert au compte à rebours. */
export interface Journee {
  cle: string
  mois: number
  nom_mois: string
  jour: number | null
  date: string
  nom: string
  theme: string
  prochaine: string
  dans_jours: number
  retenue: boolean
  campagnes: { reference: string; nom: string; annee: number }[]
}

export interface Journees { journees: Journee[]; themes: string[]; note: string }

// --- Moyens : fichiers, budget, partenariats ---------------------------------------------------------

/** Un fichier tel qu'un bénévole ou un partenaire le reçoit : de quoi le reconnaître et le télécharger. */
export interface FichierRemis {
  id: string
  nom: string
  categorie: string
  libelle_categorie: string
  type: string
  taille: number
  /** Le titre du contenu auquel il est joint, s'il l'est. */
  contenu: string
  /** Les réseaux et formats visés (« tiktok:video ») ; vide : pour tous. */
  cibles: string[]
  /** Les mêmes, lisibles : « TikTok · Vidéo ». */
  libelles_cibles: string[]
  /** L'image d'aperçu d'une vidéo, téléchargée avec les droits de la vidéo. */
  miniature: { id: string; nom: string; taille: number } | null
  /** Pour une vidéo d'une campagne clôturée : le moment où elle s'efface du serveur. */
  efface_le: string | null
  /** Le jour de publication prévu (AAAA-MM-JJ), lu dans le dossier déposé ou choisi. */
  jour: string | null
}

export interface Fichier extends FichierRemis {
  contenu_id: string | null
  /** Le début de l'empreinte SHA-256 : pour vérifier qu'un fichier reçu est le bon. */
  empreinte: string
  pour_benevoles: boolean
  pour_partenaires: boolean
  depose_le: string
  revision: number
  /** Les dimensions mesurées au dépôt ; vides pour un PDF, un son ou un ancien fichier. */
  largeur: number | null
  hauteur: number | null
  /** Au dépôt : le même fichier était déjà là (il a seulement été complété). */
  deja_depose?: boolean
}

/** Ce que le serveur propose pour un fichier : sa forme, ce qu'elle permet, ce que le nom garde. */
export interface Proposition {
  forme: string | null
  libelle_forme: string
  compatibles: string[]
  cibles: string[]
  jour: string | null
  /** Une image nommée « couverture » : la miniature de la vidéo de son dossier. */
  couverture: boolean
}

export interface Analyse { fichiers: (Proposition & { chemin: string })[] }

export interface Rattrapage {
  fichiers: (Proposition & { id: string; nom: string; type: string; revision: number; largeur: number | null; hauteur: number | null })[]
}

/** Une ligne du tableau à vérifier avant de déposer ou d'enregistrer. */
export interface LigneReseaux {
  cle: string
  nom: string
  dossier: string
  type: string
  largeur: number | null
  hauteur: number | null
  libelle_forme: string
  compatibles: string[]
  cibles: string[]
  jour: string | null
  garder: boolean
  /** Le nom de l'image qui partira comme miniature de cette vidéo. */
  miniature: string
  /** Vrai dès qu'une main a corrigé la ligne. */
  corrigee: boolean
}

export interface ListeFichiers {
  fichiers: Fichier[]
  categories: Choix[]
  types_admis: string
  taille_max: number
  /** Une vidéo MP4 peut peser plus qu'un autre fichier. */
  video_taille_max: number
  /** Les vidéos et leurs miniatures s'effacent ce nombre de jours après la clôture. */
  videos_jours_apres_cloture: number
  place: { fichiers: number; fichiers_max: number; octets: number; octets_max: number }
  attestation: string
  /** Les déclinaisons possibles d'un support : réseau et format. */
  cibles: Choix[]
}

export interface SupportsBenevole { campagnes: { reference: string; nom: string; fichiers: FichierRemis[] }[] }

export interface LigneBudget {
  id: string
  poste: string
  categorie: string
  libelle_categorie: string
  prevu: number
  engage: number
  paye: number
  reste_a_payer: number
  depasse: boolean
  note: string
  revision: number
}

export interface Partenariat {
  id: string
  structure_id: string
  structure: string
  nature: string
  libelle_nature: string
  objet: string
  montant_demande: number | null
  montant_promis: number | null
  montant_recu: number | null
  statut: 'a_contacter' | 'demande' | 'promis' | 'recu' | 'refuse' | 'clos'
  libelle_statut: string
  prochaine_action: string
  echeance: string | null
  a_relancer: boolean
  contrepartie: string
  contrepartie_rendue: boolean
  /** La structure a répondu elle-même, depuis son espace. */
  repondu_le: string | null
  revision: number
}

/** Tout est en FCFA, en entiers : des montants déclarés, l'outil ne touche pas à l'argent. */
export interface Moyens {
  budget: {
    lignes: LigneBudget[]
    totaux: { prevu: number; engage: number; paye: number; reste_a_engager: number; reste_a_payer: number; depassement: number }
    categories: Choix[]
  }
  partenariats: {
    lignes: Partenariat[]
    totaux: { demande: number; promis: number; recu: number }
    natures: Choix[]
    statuts: Choix[]
  }
  financement: { prevu: number; couvert: number; a_trouver: number; recu: number; paye: number; solde: number
    /** Ce qui est payé, rapporté aux participations ; rien tant qu'il n'y en a pas assez pour le dire. */
    cout_par_participation: { valeur: number | null; exact: boolean } }
  note: string
}

/** Une ligne du journal d'audit, lue par le propriétaire. */
export interface EntreeJournal {
  id: string
  le: string
  action: string
  libelle: string
  objet_type: string
  objet: string
  nom_objet: string
  campagne: string
  nom_campagne: string
  qui: string
  role: Role | ''
  libelle_role: string
  details: { cle: string; valeur: string }[]
}

export interface PageJournal {
  entrees: EntreeJournal[]
  suivant: string | null
  familles?: { cle: string; libelle: string }[]
}

/** Où en est chaque bénévole de la campagne aujourd'hui (écran du jour de l'équipe). */
export interface BenevoleDuJour {
  id: string
  nom: string
  telephone: string
  zone: string
  equipe: string
  etat: 'publie' | 'choisi' | 'rien'
  titre: string
  publie_le: string | null
}

export interface PublicationsDuJour {
  jour: string
  plan_publie: boolean
  publie: number
  choisi: number
  rien: number
  benevoles: BenevoleDuJour[]
}

/** Un logo de plus sur l'attestation : la structure porteuse, le symbole du thème ou un partenaire. */
export type RoleLogo = 'porteur' | 'theme' | 'partenaire'

export interface LogoAttestation {
  fichier_id: string
  /** Le nom du fichier ; vide s'il a été retiré (le logo ne s'imprime plus). */
  fichier: string
  role: RoleLogo
  nom: string
  /** Pour un partenaire : son accord écrit (courrier, date). Sans lui, pas de logo. */
  accord: string
  imprime: boolean
}

export interface LogosAttestation {
  logos: LogoAttestation[]
  roles: Record<RoleLogo, string>
  maximum: Record<RoleLogo, number>
  revision: number
}

export interface ModeleKit {
  code: string
  titre: string
  usage: string
  largeur: number
  hauteur: number
  /** Ce que dit chaque ligne de texte adaptable (« Rôle », « Thème »…). */
  ligne1: string
  ligne2: string
  /** Le groupe où il se range : photos, vidéos, publications, autocollants. */
  famille: string
}

export interface KitCampagne {
  campagne: { reference: string; nom: string }
  identite: IdentiteCampagne
  mot_diese: string
  modeles: ModeleKit[]
  variantes: Record<string, string>
}

/** Une ligne du classement : calculée à partir des missions et des relevés, jamais enregistrée. */
export interface BenevoleClasse {
  id: string
  prenom: string
  nom: string
  telephone: string
  zone: string
  equipe: string
  niveau: 'nouveau' | 'a_demarrer' | 'debutant' | 'actif' | 'pilier'
  libelle_niveau: string
  points: number
  fiabilite: number | null
  terrain: number
  presences: number
  absences: number
  publications: number
  preuves: number
  preuves_relues: number
  preuves_manquantes: number
  derniere_activite: string | null
  a_relancer: string[]
}

export interface Classement {
  benevoles: BenevoleClasse[]
  tronque: boolean
  repartition: { niveau: BenevoleClasse['niveau']; libelle: string; nombre: number }[]
  a_relancer: number
  bareme: string
}

/** Le tableau du jour des coordinateurs : des nombres et des titres, sans nom de bénévole. */
export interface PlanResume {
  id: string
  jour: string
  etat: Plan['etat']
  libelle_etat: string
  ouvre_le: string | null
  ferme_le: string | null
  /** L'heure de fermeture qui s'applique : celle choisie, sinon 22 h le dernier jour. */
  fermeture: string
}

export interface TableauDuJour {
  campagne: { reference: string; cycle: Cycle; libelle_cycle: string; en_pause: boolean; digital: boolean; terrain: boolean }
  demandes: number
  benevoles: { habilites: number; a_relancer: number }
  digital: {
    plan_du_jour: PlanResume | null
    programmes: PlanResume[]
    jours_sans_plan: string[]
    prises_aujourdhui: number
    declarees_aujourdhui: number
    preuves_manquantes: number
    benevoles_sans_preuve: number
    releves_a_relire: number
  }
  terrain: {
    activites: { id: string; titre: string; jour: string; heure_debut: string | null; lieu: string; benevoles: number }[]
    presences_a_noter: number
  }
}

/** Les rappels du bénévole dans l'application : calculés à l'ouverture, jamais enregistrés. */
export interface RappelsBenevole {
  rappels: {
    nature: 'preuve' | 'mission' | 'publication'
    titre: string
    detail: string
    lien: string
    mission_id: string | null
    urgent: boolean
  }[]
  nombre: number
}

// --- Centre de messagerie (services/campagnes/src/campagnes/routes/messagerie.py) ---

export interface ConversationResume {
  id: string
  nature: 'salon' | 'prive'
  salon: 'equipe' | 'benevoles' | 'partenaires' | null
  titre: string
  campagne: string
  nom_campagne: string
  couleur: string
  ecriture: 'tous' | 'coordination'
  dernier_le: string | null
  dernier_auteur: string
  extrait: string
  non_lus: number
  muet: boolean
}

export interface ListeConversations {
  conversations: ConversationResume[]
  non_lus: number
  campagnes: { reference: string; nom: string }[]
  coordination: boolean
  avertissement: string
}

export interface MessageFil {
  id: string
  numero: number
  auteur: string
  role: string
  coordination: boolean
  mien: boolean
  texte: string
  envoye_le: string
  important: boolean
  epingle: boolean
  retire: boolean
  retrait: string
  reponse_a: { id: string; auteur: string; extrait: string } | null
  peut_retirer: boolean
  /** Pour l'auteur et la coordination : combien l'ont lu (0 ou 1 dans une conversation privée). */
  lu_par?: number
}

export interface Fil {
  conversation: ConversationResume
  messages: MessageFil[]
  epingles: MessageFil[]
  plus_anciens: boolean
  lu_jusqu_a: number
  participants: number
  peut_ecrire: boolean
  refus_ecriture: string
  peut_regler: boolean
  peut_epingler: boolean
  peut_marquer_important: boolean
  avertissement: string
}

export interface ContactMessagerie { compte_id: string; nom: string; role: string }

export interface ResultatRecherche {
  message_id: string
  numero: number
  conversation_id: string
  titre: string
  campagne: string
  auteur: string
  extrait: string
  envoye_le: string
}

/** Un texte de la Bibliothèque et ses fichiers, à lire, copier et télécharger sans mission. */
export interface ElementBibliotheque {
  id: string
  titre: string
  texte_publication: string
  mots_cles: string
  lien: string
  publie_le: string | null
  chaine_id: string | null
  chaine: string
  en_attente: boolean
  fichiers: { id: string; nom: string; type: string; taille: number }[]
  peut_retirer: boolean
}

export interface Bibliotheque {
  equipe: boolean
  campagnes: {
    reference: string
    nom: string
    identite: IdentiteCampagne
    chaines: { id: string | null; nom: string; elements: ElementBibliotheque[] }[]
  }[]
}

/** Un nombre de publications ou de bénévoles : exact à partir de 5, sinon « moins de 5 ». */
export interface Effectif {
  valeur: number | null
  affichage: string
}

export interface MesureChaine {
  mesure: string
  libelle: string
  declare: Cumul
  confirme: Cumul
}

export interface ChiffresChaine {
  publications: Effectif
  confirmees: Effectif
  benevoles: Effectif
  vues: Cumul
  interactions: Cumul
  mesures: MesureChaine[]
}

export interface StatistiquesChaine {
  campagne: { reference: string; nom: string }
  chaine: { id: string | null; nom: string }
  chaines: { id: string | null; nom: string }[]
  jours: number
  periodes: number[]
  debut: string
  fin: string
  totaux: ChiffresChaine
  serie: { jour: string; vues: number; minimum: boolean; interactions: number }[]
  reseaux: (ChiffresChaine & { reseau: string; nom_reseau: string })[]
  missions: (ChiffresChaine & { offre_id: string; titre: string; reseau: string; nom_reseau: string })[]
}

/** Aperçu de la coordination : la campagne telle que la voit un bénévole qui n'a encore rien pris. */
export interface ApercuBenevole {
  reference: string
  nom: string
  brouillon: boolean
  ouverte: boolean
  digital: EspaceDigital
  supports: SupportsBenevole
}

/** Aperçu de la coordination : la campagne telle que la voit le partenaire d'une structure. */
export interface ApercuPartenaire extends EspacePartenaire {
  structure_id: string | null
  structures: { id: string; nom: string }[]
  portail_ouvert: boolean
}

/** Mon parcours : ma progression dans une campagne, recalculée à chaque lecture. */
export interface ProgressionParcours {
  reference: string
  nom: string
  identite: IdentiteCampagne
  ouverte: boolean
  niveau: string
  libelle_niveau: string
  points: number
  prochain_niveau: { libelle: string; points_manquants: number } | null
  missions_terrain: number
  presences: number
  absences: number
  publications: number
  preuves: number
  preuves_relues: number
  preuves_manquantes: number
  fiabilite: number | null
  derniere_activite: string | null
}

/** Une mission de mon historique, avec ce qu'elle m'a rapporté. */
export interface LigneParcours {
  id: string
  campagne: string
  nom_campagne: string
  titre: string
  jour: string | null
  genre: 'terrain' | 'digitale'
  libelle_genre: string
  resultat: string
  libelle_resultat: string
  points: number
}

export interface Parcours {
  campagnes: ProgressionParcours[]
  points_cumules: number
  niveaux: { cle: string; libelle: string; seuil: number }[]
  historique: LigneParcours[]
  historique_tronque: boolean
  regle: string
}

// --- Les deux catalogues (campagnes, missions) et ce que les partenaires proposent ---------------

export type TypeMission = 'terrain' | 'formation' | 'creation' | 'publication' | 'direct'
export type Famille = 'terrain' | 'en_ligne'
export type EtatMission = 'ouverte' | 'a_venir' | 'complete' | 'passee'
export type NaturePartenariat = 'financier' | 'materiel' | 'technique' | 'communication' | 'lieu' | 'autre'
export type StatutProposition = 'en_attente' | 'acceptee' | 'declinee' | 'retiree'

export interface MissionCatalogue {
  id: string
  type: TypeMission
  libelle_type: string
  famille: Famille
  libelle_famille: string
  titre: string
  description: string
  campagne: string
  nom_campagne: string
  theme: string
  couleur: string
  commune: string
  langues: string
  organisateur: string
  ouverture_le: string | null
  jour: string
  /** Le dernier jour d'une publication de longue durée. */
  fin: string | null
  heure_debut: string | null
  heure_fin: string | null
  etat: EtatMission
  places: number | null
  libres: number | null
  reseaux: string[]
  offres: { id: string; nom_reseau: string; nom_format: string }[]
  max_choix?: number
  /** Vides sans compte. */
  lieu: string
  referent: string
  /** Pour un bénévole ; absent sinon. */
  inscrit?: boolean
  /** Pour un partenaire : l'état de ce que sa structure a proposé. */
  proposition?: StatutProposition | null
}

export interface CampagneCatalogue {
  reference: string
  nom: string
  theme: string
  slogan: string
  objectif: string
  mode: 'physique' | 'digitale' | 'mixte'
  couleur: string
  organisateur: string
  region: string
  commune: string
  langues: string
  debut_le: string | null
  fin_le: string | null
  etat: 'en_cours' | 'a_venir'
  recrute: boolean
  missions: number
  missions_ouvertes: number
  types: { type: TypeMission; libelle_type: string; famille: Famille; nombre: number }[]
  rejointe?: boolean
}

export interface Catalogue {
  missions: MissionCatalogue[]
  campagnes: CampagneCatalogue[]
  types: { cle: TypeMission; libelle: string; famille: Famille; libelle_famille: string }[]
}

export interface Proposition {
  id: string
  genre: 'participation' | 'campagne'
  libelle_apport: string
  apport: string
  nom: string
  theme: string
  objectif: string
  public: string
  commune: string
  debut_le: string | null
  fin_le: string | null
  statut: StatutProposition
  libelle_statut: string
  reponse: string
  envoyee_le: string
  revision: number
  structure: string
  campagne: string | null
  nom_campagne: string
  mission: { id: string; titre: string; libelle_nature: string; jour: string | null; heure_debut: string | null; heure_fin: string | null; lieu: string } | null
}

/** Une publication de la page d'accueil ; `visible`, `jusqu_au` et `revision` pour l'équipe. */
export interface Affiche {
  id: string
  genre: 'banniere' | 'publication' | 'publicite'
  libelle_genre: string
  titre: string
  texte: string
  lien: string
  libelle_lien: string
  debut_le: string
  image: string | null
  visible?: boolean
  jusqu_au?: string | null
  revision?: number
}

export type EspaceEvenement = 'sensibilisation' | 'formation'
export type GenreEvenement = 'webinaire' | 'expose' | 'live'
/** Un webinaire, un exposé ou un live, tel que tout le monde le lit. */
export interface Evenement {
  id: string
  espace: EspaceEvenement
  libelle_espace: string
  genre: GenreEvenement
  libelle_genre: string
  titre: string
  description: string
  intervenant: string
  partenaires: string
  campagne: string
  nom_campagne: string
  couleur: string
  jour: string
  heure_debut: string | null
  heure_fin: string | null
  lieu: string
  etat: 'ouvert' | 'complet' | 'passe' | 'annule'
  libres: number | null
  inscrit: boolean
  /** Vide tant que l'on n'est pas inscrit, sauf pour un live. */
  lien: string
  compte_rendu: string
  rediffusion: string
}
/** Le même, pour la direction. */
export interface EvenementGere extends Evenement {
  places: number | null
  inscrits: number
  statut: 'brouillon' | 'annonce' | 'tenu' | 'annule'
  libelle_statut: string
  participants: Comptage
  revision: number
}
export interface ChiffreRapport { libelle: string; valeur: string }
export interface RapportPublic {
  campagne: string
  nom_campagne: string
  theme: string
  couleur: string
  commune: string
  debut_le: string | null
  fin_le: string | null
  objectif: string
  organisateur: string
  titre: string
  recit: string
  appris: string
  reutiliser: string
  chiffres: ChiffreRapport[]
  publie_le: string
  evenements?: Evenement[]
}
export interface RapportEcrit {
  titre: string
  recit: string
  appris: string
  reutiliser: string
  publie_le: string | null
  revision: number | null
  chiffres: ChiffreRapport[]
}
