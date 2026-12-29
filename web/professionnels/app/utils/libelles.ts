import type { Annonce, EtatFormation, Statut } from '~/types/professionnels'

export const METIERS: Record<string, string> = {
  infirmier: 'Infirmier, infirmière',
  sage_femme: 'Sage-femme',
  medecin: 'Médecin',
  pharmacien: 'Pharmacien, pharmacienne',
  technicien: 'Technicien, technicienne de santé',
  aide_soignant: 'Aide-soignant, aide-soignante',
  autre: 'Autre métier de la santé',
}
export const nomMetier = (cle: string) => METIERS[cle] ?? cle

/** Pourquoi signaler un message de groupe ; « patient » le cache aussitôt. */
export const MOTIFS_SIGNALEMENT: Record<string, string> = {
  patient: 'Il parle d\'un patient',
  identite: 'Il révèle qui est quelqu\'un',
  irrespect: 'Insulte ou manque de respect',
  danger: 'Conseil dangereux',
  autre: 'Autre raison',
}

export const THEMES: Record<string, string> = {
  soins: 'Soins infirmiers',
  urgences: 'Urgences',
  mere_enfant: 'Mère et enfant',
  medicaments: 'Médicaments',
  laboratoire: 'Laboratoire et imagerie',
  hygiene: 'Hygiène et infections',
  prevention: 'Prévention et santé publique',
  gestion: 'Accueil et gestion',
  numerique: 'Numérique en santé',
  autre: 'Autre thème',
}
export const nomTheme = (cle: string) => THEMES[cle] ?? cle

export const ETATS_FORMATION: Record<EtatFormation, string> = {
  ouvert: 'Ouvert',
  bientot: 'Bientôt',
  clos: 'Inscriptions closes',
  en_cours: 'En cours',
  termine: 'Terminé',
}

export const STATUTS: Record<Statut, string> = {
  en_attente: 'À vérifier',
  valide: 'Vérifié',
  refuse: 'Refusé',
  suspendu: 'Suspendu',
}
export const STATUTS_ANNONCE: Record<Annonce['statut'], string> = {
  proposee: 'Proposée',
  publiee: 'En ligne',
  refusee: 'Refusée',
  retiree: 'Retirée',
  pourvue: 'Pourvue',
}

/** « 0 » : gratuit ; vide : non précisé. */
export const nomCout = (cout: number | null) => (cout === null ? '' : cout === 0 ? 'Gratuit' : formaterFcfa(cout))
export const aujourdhui = () => new Date().toISOString().slice(0, 10)
/** Passée, une annonce ne se voit plus chez les professionnels. */
export const estPassee = (a: Annonce) => !!a.date_limite && a.date_limite < aujourdhui()
