import type { EspaceEvenement, Evenement, GenreEvenement } from '~/types/campagnes'

/** Les genres d'événement, avec leur couleur et leur dessin (comme les types de mission). */
export const GENRES_EVENEMENT: Record<GenreEvenement, { nom: string; couleur: string; trace: string; scene: Scene; ou: string; exemple: string }> = {
  webinaire: { nom: 'Webinaire', couleur: '#1f5f8f', trace: 'M3 5h18v11H3zM9 20h6M12 16v4M10.5 8l4 2.5-4 2.5z', scene: 'creation', ou: 'En ligne sur', exemple: 'Google Meet' },
  expose: { nom: 'Exposé', couleur: '#8a5608', trace: 'M4 4h16v11H4zM12 15v5M8 20h8M8 8h8M8 11h5', scene: 'formation', ou: 'Lieu', exemple: 'Maison des jeunes, ou en ligne' },
  live: { nom: 'Live', couleur: '#a8321f', trace: TYPES_MISSION.direct.trace, scene: 'direct', ou: 'Page qui diffuse', exemple: 'Page Facebook de la campagne' },
}

export const ESPACES_EVENEMENT: Record<EspaceEvenement, { nom: string; aide: string }> = {
  sensibilisation: { nom: 'Sensibilisation', aide: 'Pour comprendre et en parler autour de soi.' },
  formation: { nom: 'Formation', aide: 'Pour apprendre, avec quelqu\'un du métier.' },
}

export const ETATS_EVENEMENT: { cle: Evenement['etat']; nom: string }[] = [
  { cle: 'ouvert', nom: 'Ouvert à l\'inscription' },
  { cle: 'complet', nom: 'Complet' },
  { cle: 'passe', nom: 'Déjà passé' },
  { cle: 'annule', nom: 'Annulé' },
]

/** Encore à venir, même complet. */
export const aVenir = (e: Evenement) => e.etat === 'ouvert' || e.etat === 'complet'

export function etatEvenement(e: Evenement): string {
  if (e.etat === 'ouvert') return e.libres === null ? 'Inscription ouverte' : `${e.libres} place${e.libres > 1 ? 's' : ''} libre${e.libres > 1 ? 's' : ''}`
  if (e.etat === 'passe') return e.rediffusion ? 'À revoir' : 'Terminé'
  return e.etat === 'complet' ? 'Complet' : 'Annulé'
}
