import type { CampagneCatalogue, EtatMission, MissionCatalogue, TypeMission } from '~/types/campagnes'

/** Le classement des missions : à chaque type sa couleur (le blanc s'y lit) et son dessin. */
export const TYPES_MISSION: Record<TypeMission, { couleur: string; trace: string; aide: string }> = {
  terrain: { couleur: '#17693f', trace: 'M12 21s7-6.2 7-11a7 7 0 1 0-14 0c0 4.8 7 11 7 11zM12 12.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z', aide: 'Stands, causeries, porte-à-porte.' },
  formation: { couleur: '#8a5608', trace: 'M2 9l10-5 10 5-10 5L2 9zM6 11.5V16c3 3 9 3 12 0v-4.5M22 9v6', aide: 'Apprendre avant d\'aller vers les gens.' },
  creation: { couleur: '#8d3a6b', trace: 'M4 20l4-1L19 8l-3-3L5 16l-1 4zM14 7l3 3M13 20h7', aide: 'Affiches, vidéos, textes, traductions.' },
  publication: { couleur: '#1f5f8f', trace: 'M12 15V4M8 8l4-4 4 4M5 13v6h14v-6', aide: 'Partager sur vos réseaux.' },
  direct: { couleur: '#a8321f', trace: 'M12 14a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM7.5 16.5a6 6 0 0 1 0-9M16.5 7.5a6 6 0 0 1 0 9M5 19a10 10 0 0 1 0-14M19 5a10 10 0 0 1 0 14', aide: 'Animer ou soutenir un direct.' },
}

export const ETATS_MISSION: { cle: EtatMission; nom: string }[] = [
  { cle: 'ouverte', nom: 'Ouverte à l\'inscription' },
  { cle: 'a_venir', nom: 'Bientôt' },
  { cle: 'complete', nom: 'Complète' },
  { cle: 'passee', nom: 'Terminée' },
]

/** Ce que la carte dit en bas : s'inscrire, attendre, ou trop tard. */
export function etatMission(m: MissionCatalogue): string {
  if (m.etat === 'ouverte') return m.libres === null ? 'Inscription ouverte' : `${m.libres} place${m.libres > 1 ? 's' : ''} libre${m.libres > 1 ? 's' : ''}`
  if (m.etat === 'a_venir') return m.ouverture_le && m.ouverture_le > aujourdHui() ? `Ouvre ${jourLong(m.ouverture_le)}` : 'Bientôt'
  return m.etat === 'complete' ? 'Complète' : 'Terminée'
}

/** « samedi 26 déc. », ou « jusqu'au … » pour une publication qui dure. */
export const quandMission = (m: MissionCatalogue) =>
  m.fin && m.fin !== m.jour ? `Jusqu'au ${jourLong(m.fin)}` : m.type === 'creation' ? `À remettre ${jourLong(m.jour)}` : jourLong(m.jour)

export const ouMission = (m: MissionCatalogue) =>
  m.famille === 'en_ligne' ? m.reseaux.join(', ') || m.lieu || 'En ligne' : m.lieu || m.commune || 'Lieu à préciser'

export const etatCampagne = (c: CampagneCatalogue) =>
  c.etat === 'en_cours' ? 'En cours' : c.debut_le ? `Débute ${jourLong(c.debut_le)}` : 'Bientôt'

/** « Sikasso » se trouve aussi en tapant « SIKASSO », « campagne » en tapant « càmpagne ». */
export const sansAccent = (texte: string) => texte.normalize('NFD').replace(/[\u0300-\u036F]/g, '').toLowerCase()
export const contientLesMots = (recherche: string, ...textes: string[]) => {
  const dans = sansAccent(textes.join(' '))
  return sansAccent(recherche).split(/\s+/).every(mot => dans.includes(mot))
}
