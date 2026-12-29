import type { CentreEquipe, Changement, Etape, Fiche, Horaire } from '~/types/annuaire'

export const JOURS = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche']
/** Rang du jour, lundi d'abord. Bamako est à l'heure UTC toute l'année. */
export const rangDuJour = () => (new Date().getUTCDay() + 6) % 7

export function nomHoraire(h: Horaire | null | undefined): string {
  if (!h) return 'Fermé'
  return h.pause_debut ? `${h.ouvre} à ${h.pause_debut}, puis ${h.pause_fin} à ${h.ferme}` : `${h.ouvre} à ${h.ferme}`
}

/** Le numéro sans l'indicatif, comme on le dit à Bamako. */
export const numeroCourt = (e164: string) => formaterTelephone(e164).replace('+223 ', '')

export const MOTIFS: Record<string, string> = {
  telephone: 'Le téléphone ne marche pas',
  horaires: 'Les horaires sont faux',
  services: 'Un service n\'est pas proposé',
  lieu: 'Le lieu est faux',
  ferme: 'Le centre est fermé définitivement',
}

/** Dessins des services (traits, dans un carré de 24). */
export const DESSINS: Record<string, string> = {
  urgences: 'M3 12h4l2-6 4 12 2-6h6',
  consultation: 'M6 3v6a4 4 0 0 0 8 0V3M10 13v3a5 5 0 0 0 10 0v-3M20 13a2 2 0 1 0 0-4 2 2 0 0 0 0 4',
  maternite: 'M12 21s-8-5-8-11a4.5 4.5 0 0 1 8-2.5A4.5 4.5 0 0 1 20 10c0 6-8 11-8 11zM12 11v5M9.5 13.5h5',
  depistage: 'M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11zM9 14l2 2 4-4',
  nuit: 'M20 14.500A8.500 8.500 0 0 1 9.500 4 8.500 8.500 0 1 0 20 14.500z',
  vaccination: 'M18 2l4 4M20 4l-4 4M13 5l6 6-9 9H4v-6zM9 9l3 3M4 20l-2 2',
  enfants: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9 10v.1M15 10v.1M8.5 14.5a4.5 4.5 0 0 0 7 0',
  dents: 'M7 3c-3 0-4 3-3 6 1 2 1 4 1.5 8 .3 3 2.5 4 3 1l1-5c.2-1.5 2.800-1.5 3 0l1 5c.5 3 2.700 2 3-1 .5-4 .5-6 1.5-8 1-3 0-6-3-6-2 0-2 1-4 1S9 3 7 3z',
  yeux: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6',
  analyses: 'M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3M7.5 15h9',
  imagerie: 'M4 4h16v16H4zM12 7v10M8 9.5c2-1 6-1 8 0M8 13c2-1 6-1 8 0',
  medicaments: 'M10 20a5 5 0 0 1-7-7l7-7a5 5 0 0 1 7 7zM7 10l6 6',
}

export const ficheVide = (): Fiche => ({
  nom: '', type: 'cscom', commune: '', quartier: '', repere: '', telephone: '', telephone_2: '',
  toujours_ouvert: false, horaires: Array(7).fill(null), ferme_les_feries: false, services: [], latitude: null, longitude: null,
})

/** La fiche seule, copiée : ce que le formulaire modifie et ce que l'API accepte. */
export function ficheDe(c: CentreEquipe): Fiche {
  return {
    nom: c.nom, type: c.type, commune: c.commune, quartier: c.quartier, repere: c.repere,
    telephone: numeroCourt(c.telephone), telephone_2: numeroCourt(c.telephone_2),
    toujours_ouvert: c.toujours_ouvert, horaires: c.horaires.map(h => (h ? { ...h } : null)),
    ferme_les_feries: c.ferme_les_feries,
    services: [...c.services], latitude: c.latitude, longitude: c.longitude,
  }
}

/** Pourquoi une fiche est dans la file, ou où elle en est. */
export function etatFiche(c: CentreEquipe): string {
  if (c.statut === 'retire') return `Retirée : ${c.motif_retrait}`
  if (c.signalements.length) return `Erreur signalée : ${c.signalements.map(m => MOTIFS[m] ?? m).join(', ').toLowerCase()}`
  const essais = c.essais ? `, sans réponse ${c.essais} fois` : ''
  if (!c.verifie_le) return `Jamais vérifiée${essais}`
  return `Vérifiée le ${formaterDate(c.verifie_le)}${c.a_confirmer ? ', à refaire' : ''}${c.latitude === null ? ', pas encore sur la carte' : ''}${essais}`
}

/** Ce que le navigateur ne contrôle pas lui-même ; vide si tout va bien. */
export function erreurDeSaisie(f: Fiche): string {
  if (!f.toujours_ouvert && !f.horaires.some(Boolean)) return 'Indiquez au moins un jour d\'ouverture.'
  if (f.horaires.some(h => h && h.ouvre === h.ferme)) return 'Un jour s\'ouvre et se ferme à la même heure.'
  if (f.horaires.some(h => h?.pause_debut && !(h.ouvre < h.pause_debut && h.pause_debut < h.pause_fin! && h.pause_fin! < h.ferme))) return 'La pause se place entre l\'ouverture et la fermeture.'
  if (!f.services.length) return 'Cochez au moins un service.'
  return ''
}

const CHAMPS: Record<string, string> = {
  nom: 'Nom', type: 'Type', commune: 'Commune', quartier: 'Quartier', repere: 'Repère', telephone: 'Téléphone',
  telephone_2: 'Autre téléphone', toujours_ouvert: 'Ouvert 24 h/24', horaires: 'Horaires',
  ferme_les_feries: 'Fermé les jours fériés', services: 'Services', latitude: 'Position', longitude: 'Position',
}

/** Ce qui s'est passé, en une phrase. */
export function nomEtape(e: Etape): string {
  if (e.action === 'centre.verifie') return e.mode === 'sur_place' ? 'a vérifié la fiche sur place' : 'a vérifié la fiche par téléphone'
  if (e.action === 'centre.retire') return `a retiré la fiche : ${e.motif}`
  return ({
    'centre.ajoute': 'a ajouté le centre', 'centre.importe': 'a ajouté le centre depuis un fichier',
    'centre.corrige': 'a corrigé la fiche', 'centre.sans_reponse': 'a appelé, sans réponse',
  } as Record<string, string>)[e.action] ?? e.action
}

/** « Téléphone : 20 22 00 01, puis 20 22 00 09 ». `noms` donne le nom d'un code (service, commune). */
export function nomChangement(c: Changement, noms: (code: string) => string): string {
  const dire = (v: unknown): string => {
    if (v === null || v === undefined || v === '') return 'rien'
    if (typeof v === 'boolean') return v ? 'oui' : 'non'
    if (c.champ === 'horaires') return (v as (Horaire | null)[]).map((h, i) => `${JOURS[i]!.slice(0, 3).toLowerCase()}. ${nomHoraire(h).toLowerCase()}`).join(' ; ')
    if (Array.isArray(v)) return v.map(x => noms(String(x))).join(', ') || 'rien'
    if (c.champ.startsWith('telephone')) return numeroCourt(String(v))
    return noms(String(v))
  }
  return `${CHAMPS[c.champ] ?? c.champ} : ${dire(c.avant)}, puis ${dire(c.apres)}`
}
