import type { LocationQueryRaw } from 'vue-router'

/**
 * Les cinq pages d'une campagne et leurs rubriques. Une rubrique s'ouvre dans sa page
 * (`?voir=releves`) ; l'ancienne adresse de chacune (/campagnes/CA-101/releves) y renvoie
 * (middleware/anciennes-adresses.global.ts).
 */
export type PageEquipe = '' | 'publier' | 'equipe' | 'resultats' | 'preparation'

export const PAGES_EQUIPE: Record<PageEquipe, string> = {
  '': 'Aujourd\'hui', 'publier': 'Publier', 'equipe': 'Équipe', 'resultats': 'Résultats', 'preparation': 'Préparer',
}

export const RUBRIQUES = {
  journee: { page: '', nom: 'Envoyer un texte déjà prêt' },
  releves: { page: '', nom: 'Chiffres déclarés' },
  signalements: { page: '', nom: 'Signalements' },
  calendrier: { page: 'publier', nom: 'Calendrier et cibles' },
  activites: { page: 'equipe', nom: 'Activités' },
  missions: { page: 'equipe', nom: 'Missions de terrain' },
  presences: { page: 'equipe', nom: 'Équipe et présences' },
  niveaux: { page: 'equipe', nom: 'Bénévoles par niveau' },
  indicateurs: { page: 'resultats', nom: 'Indicateurs' },
  statistiques: { page: 'resultats', nom: 'Statistiques des chaînes' },
  bilan: { page: 'resultats', nom: 'Bilan détaillé' },
  cadrage: { page: 'preparation', nom: 'Cadrage et identité' },
  plan: { page: 'preparation', nom: 'Plan d\'action' },
  textes: { page: 'preparation', nom: 'Textes' },
  bibliotheque: { page: 'preparation', nom: 'Bibliothèque' },
  fichiers: { page: 'preparation', nom: 'Fichiers' },
  moyens: { page: 'preparation', nom: 'Argent et partenaires' },
} as const satisfies Record<string, { page: PageEquipe; nom: string }>

export type Rubrique = keyof typeof RUBRIQUES

/** « /campagnes/CA-101/equipe », ou « /campagnes/CA-101 » pour Aujourd'hui. */
export const adressePage = (reference: string, page: PageEquipe = '') =>
  `/campagnes/${reference}${page ? `/${page}` : ''}`

/** L'adresse d'une rubrique, ouverte dans sa page. */
export const adresseRubrique = (reference: string, rubrique: Rubrique, query: LocationQueryRaw = {}) =>
  ({ path: adressePage(reference, RUBRIQUES[rubrique].page), query: { voir: rubrique, ...query } })

/** La rubrique demandée par `?voir=`, si elle appartient bien à cette page. */
export function rubriqueDe(page: PageEquipe, voir: unknown): Rubrique | null {
  const cle = String(voir ?? '')
  return Object.hasOwn(RUBRIQUES, cle) && RUBRIQUES[cle as Rubrique].page === page ? cle as Rubrique : null
}

/** Les anciennes pages d'une campagne, devenues une page ou une rubrique. */
export const ANCIENNES_PAGES: Record<string, { page: PageEquipe } | { rubrique: Rubrique }> = {
  tableau: { page: '' },
  programmation: { page: 'publier' },
  aujourdhui: { page: 'equipe' },
  digital: { rubrique: 'calendrier' },
  benevoles: { rubrique: 'niveaux' },
  contenus: { rubrique: 'textes' },
  ...Object.fromEntries((Object.keys(RUBRIQUES) as Rubrique[])
    .filter(r => !['journee', 'calendrier', 'niveaux', 'textes'].includes(r))
    .map(r => [r, { rubrique: r }])),
}
