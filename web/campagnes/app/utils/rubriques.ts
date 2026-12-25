import type { LocationQueryRaw } from 'vue-router'
import type { Espace } from '~/types/campagnes'

/**
 * Les espaces d'une campagne et leurs rubriques (décision D80). Chaque espace rassemble un métier :
 * qui tient les bénévoles y trouve tout ce qui les concerne, et rien d'autre. Une rubrique s'ouvre
 * dans son espace (`?voir=releves`) ; les adresses d'avant y renvoient
 * (middleware/anciennes-adresses.global.ts).
 */
export type PageEquipe = '' | Espace

export const ESPACES: Record<Espace, { nom: string; aide: string; trace: string }> = {
  cadrage: { nom: 'Cadrage', aide: 'Objectif, plan, textes, fichiers, accords', trace: 'M9 4h6v3H9zM9 5H6v16h12V5h-3M9 12h6M9 16h4' },
  publications: { nom: 'Publications', aide: 'Publier, calendrier, chiffres', trace: 'M3 11v3l12 5V6L3 11zM18 9a4 4 0 0 1 0 7M6 15v4h3v-3' },
  benevoles: { nom: 'Bénévoles', aide: 'Équipe, missions, présences', trace: 'M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21v-2a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v2M16 3.5a4 4 0 0 1 0 7.5M22 21v-2a5 5 0 0 0-3.5-4.8' },
  budget: { nom: 'Budget', aide: 'Dépenses, soutiens, partenaires', trace: 'M3 7h18v12H3zM3 11h18M7 15h4' },
  resultats: { nom: 'Résultats', aide: 'Chiffres, rapport, bilan', trace: 'M4 20V10M10 20V4M16 20v-7M21 20H3' },
}
export const CLES_ESPACES = Object.keys(ESPACES) as Espace[]

/** `aussi` : un autre espace en a besoin ; qui n'a que celui-là l'ouvre aussi (l'API est d'accord). */
interface FicheRubrique { page: Espace; nom: string; aide: string; aussi?: Espace; digital?: boolean; voisines: string[] }
export const RUBRIQUES = {
  cadrage: { page: 'cadrage', nom: 'Cadrage et identité', aide: 'Objectif, public, dates, logo et couleur.', voisines: ['plan', 'textes', 'indicateurs'] },
  plan: { page: 'cadrage', nom: 'Plan d\'action', aide: 'Qui fait quoi, pour quand, et les risques.', voisines: ['cadrage', 'activites', 'budget'] },
  textes: { page: 'cadrage', nom: 'Textes', aide: 'Les messages, leurs versions et leur relecture.', aussi: 'publications', voisines: ['fichiers', 'publications', 'bibliotheque'] },
  fichiers: { page: 'cadrage', nom: 'Fichiers', aide: 'Vidéos, affiches, sons et documents.', aussi: 'publications', voisines: ['textes', 'publications', 'bibliotheque'] },
  bibliotheque: { page: 'cadrage', nom: 'Bibliothèque', aide: 'Ce que bénévoles et partenaires peuvent lire.', aussi: 'publications', voisines: ['textes', 'fichiers'] },
  calendrier: { page: 'publications', nom: 'Calendrier et cibles', aide: 'Tout ce qui est prévu, et les objectifs de vues.', digital: true, voisines: ['publications', 'textes', 'releves'] },
  journee: { page: 'publications', nom: 'Envoyer un texte déjà prêt', aide: 'Un texte validé part aux bénévoles aujourd\'hui.', digital: true, voisines: ['textes', 'benevoles'] },
  releves: { page: 'publications', nom: 'Chiffres déclarés', aide: 'Les vues et partages déclarés le soir.', digital: true, voisines: ['statistiques', 'niveaux'] },
  niveaux: { page: 'benevoles', nom: 'Bénévoles par niveau', aide: 'Les plus actifs, les nouveaux, qui relancer.', voisines: ['missions', 'releves'] },
  activites: { page: 'benevoles', nom: 'Activités', aide: 'Causeries, formations, directs, et les places à prendre.', voisines: ['missions', 'presences', 'budget'] },
  missions: { page: 'benevoles', nom: 'Missions de terrain', aide: 'Qui fait quoi, et les attestations.', voisines: ['activites', 'presences'] },
  presences: { page: 'benevoles', nom: 'Équipe et présences', aide: 'Confier une activité à tous et noter qui est venu.', voisines: ['activites', 'missions', 'niveaux'] },
  signalements: { page: 'benevoles', nom: 'Signalements', aide: 'Les problèmes signalés par les bénévoles.', voisines: ['missions'] },
  indicateurs: { page: 'resultats', nom: 'Indicateurs', aide: 'Vos objectifs et où vous en êtes.', voisines: ['bilan', 'cadrage'] },
  statistiques: { page: 'resultats', nom: 'Statistiques des chaînes', aide: 'Vues par chaîne, réseau et mission.', aussi: 'publications', digital: true, voisines: ['releves', 'bilan'] },
  bilan: { page: 'resultats', nom: 'Bilan détaillé', aide: 'Tous les totaux, les avis des bénévoles, les exports.', voisines: ['indicateurs', 'budget'] },
} as const satisfies Record<string, FicheRubrique>

export type Rubrique = keyof typeof RUBRIQUES
export const CLES_RUBRIQUES = Object.keys(RUBRIQUES) as Rubrique[]
export const ficheRubrique = (r: Rubrique): FicheRubrique => RUBRIQUES[r]
/** Ce qu'un responsable des bénévoles lit hors de son espace, sans rien y changer. */
export const LUES_PAR_LE_RESPONSABLE: Rubrique[] = ['plan', 'fichiers', 'bibliotheque', 'calendrier', 'indicateurs']
/** Les rubriques réservées à la direction, même dans l'espace du responsable des bénévoles. */
export const DE_LA_DIRECTION: Rubrique[] = ['signalements']

/** « /campagnes/CA-101/benevoles », ou « /campagnes/CA-101 » pour la vue d'ensemble. */
export const adressePage = (reference: string, page: PageEquipe = '') =>
  `/campagnes/${reference}${page ? `/${page}` : ''}`

/** L'adresse d'une rubrique, ouverte dans son espace. */
export const adresseRubrique = (reference: string, rubrique: Rubrique, query: LocationQueryRaw = {}) =>
  ({ path: adressePage(reference, RUBRIQUES[rubrique].page), query: { voir: rubrique, ...query } })

export const estRubrique = (cle: unknown): cle is Rubrique => typeof cle === 'string' && Object.hasOwn(RUBRIQUES, cle)
export const estEspace = (cle: unknown): cle is Espace => typeof cle === 'string' && Object.hasOwn(ESPACES, cle)

/** Les pages d'avant, devenues un espace ou une rubrique. */
export const ANCIENNES_PAGES: Record<string, { page: PageEquipe } | { rubrique: Rubrique }> = {
  tableau: { page: '' },
  programmation: { page: 'publications' },
  publier: { page: 'publications' },
  equipe: { page: 'benevoles' },
  aujourdhui: { page: 'benevoles' },
  preparation: { page: 'cadrage' },
  moyens: { page: 'budget' },
  digital: { rubrique: 'calendrier' },
  contenus: { rubrique: 'textes' },
  // « cadrage » et « benevoles » sont maintenant le nom d'un espace.
  ...Object.fromEntries(CLES_RUBRIQUES.filter(r => r !== 'cadrage').map(r => [r, { rubrique: r }])),
}
