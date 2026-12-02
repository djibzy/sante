import type { Campagne } from '~/types/campagnes'

/** Le cadrage d'une campagne tel qu'il se saisit (les canaux en une ligne, séparés par des virgules). */
export interface Cadrage {
  nom: string
  theme: string
  mode: 'physique' | 'digitale' | 'mixte'
  structure_id: string
  region: string
  commune: string
  lieux: string
  public: string
  taille_audience: number | null
  langues: string
  debut_le: string
  fin_le: string
  objectif: string
  changement: string
  canaux: string
  constat: string
  sources_constat: string
  relecture_clinique_requise: boolean
  portail_partenaire: boolean
  objectif_partenaire: string
  recrutement_ouvert: boolean
  conservation_jusqu_au: string
}

export function cadrageVide(): Cadrage {
  return {
    nom: '', theme: '', mode: 'mixte', structure_id: '', region: '', commune: '', lieux: '',
    public: '', taille_audience: null, langues: '', debut_le: '', fin_le: '', objectif: '',
    changement: '', canaux: '', constat: '', sources_constat: '',
    relecture_clinique_requise: true, portail_partenaire: false,
    objectif_partenaire: '', recrutement_ouvert: false, conservation_jusqu_au: '',
  }
}

export function cadrageDe(c: Campagne): Cadrage {
  return {
    nom: c.nom, theme: c.theme, mode: c.mode, structure_id: c.structure?.id ?? '', region: c.region,
    commune: c.commune, lieux: c.lieux, public: c.public, taille_audience: c.taille_audience,
    langues: c.langues, debut_le: c.debut_le ?? '', fin_le: c.fin_le ?? '', objectif: c.objectif,
    changement: c.changement, canaux: c.canaux.join(', '),
    constat: c.constat, sources_constat: c.sources_constat,
    relecture_clinique_requise: c.relecture_clinique_requise,
    portail_partenaire: c.portail_partenaire ?? false,
    objectif_partenaire: c.objectif_partenaire ?? '',
    recrutement_ouvert: c.recrutement_ouvert ?? false,
    // La date calculée (fin + durée par défaut) n'est pas un choix : on ne renvoie que celle fixée.
    conservation_jusqu_au: c.conservation_fixee ?? '',
  }
}

/** Le corps attendu par l'API : dates vides et structure vide deviennent « rien ». */
export function corpsCadrage(c: Cadrage, revision?: number): Record<string, unknown> {
  return {
    ...c,
    structure_id: c.structure_id || null,
    taille_audience: c.taille_audience === null || Number.isNaN(c.taille_audience) ? null : c.taille_audience,
    debut_le: c.debut_le || null,
    fin_le: c.fin_le || null,
    conservation_jusqu_au: c.conservation_jusqu_au || null,
    canaux: c.canaux.split(',').map(canal => canal.trim()).filter(Boolean),
    ...(revision === undefined ? {} : { revision_attendue: revision }),
  }
}
