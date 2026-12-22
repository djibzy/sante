import type { Formation } from '~/types/professionnels'

/** Les choix faits dans le catalogue ; vide : tout. Ils vivent dans l'adresse, qui se partage. */
export interface FiltresFormations {
  etat: string
  mois: string // « 2027-01 »
  theme: string
  metier: string
  ville: string // EN_LIGNE, ou une ville en minuscules
  prix: string // « gratuit » ou « payant »
}
export const EN_LIGNE = 'en-ligne'
export const FILTRES_VIDES: FiltresFormations = { etat: '', mois: '', theme: '', metier: '', ville: '', prix: '' }

export const cleVille = (ville: string) => ville.trim().toLowerCase()

/** « sauf » : le filtre laissé de côté, pour compter ce que donnerait chacun de ses choix. */
export function correspond(f: Formation, c: FiltresFormations, sauf?: keyof FiltresFormations): boolean {
  const essais: Record<keyof FiltresFormations, (v: string) => boolean> = {
    etat: v => f.etat === v,
    mois: v => !!f.debut_le?.startsWith(v),
    theme: v => f.theme === v,
    metier: v => !f.metiers.length || f.metiers.includes(v), // sans métier : pour tous
    ville: v => (v === EN_LIGNE ? f.en_ligne : cleVille(f.ville) === v),
    // Un prix non précisé n'est ni gratuit ni payant.
    prix: v => (v === 'gratuit' ? f.cout_fcfa === 0 : !!f.cout_fcfa),
  }
  return (Object.keys(essais) as (keyof FiltresFormations)[]).every(k => k === sauf || !c[k] || essais[k](c[k]))
}

/** Les six mois à partir d'aujourd'hui : « 2027-01 », « Janvier », « 2027 ». */
export function sixMois(jour: string): { cle: string, nom: string, annee: number }[] {
  const [annee, mois] = jour.split('-').map(Number)
  return Array.from({ length: 6 }, (_, i) => {
    const d = new Date(Date.UTC(annee!, mois! - 1 + i, 1))
    const nom = new Intl.DateTimeFormat('fr-FR', { month: 'long', timeZone: 'UTC' }).format(d)
    return { cle: d.toISOString().slice(0, 7), nom: nom.charAt(0).toUpperCase() + nom.slice(1), annee: d.getUTCFullYear() }
  })
}

const moisCourt = new Intl.DateTimeFormat('fr-FR', { month: 'short', timeZone: 'UTC' })
export const jourEtMois = (iso: string) => ({ jour: Number(iso.slice(8, 10)), mois: moisCourt.format(new Date(`${iso}T00:00:00Z`)) })

export const ouSuivre = (f: Formation) => [f.ville, f.en_ligne ? 'en ligne' : ''].filter(Boolean).join(' et ')
export const pourQui = (f: Formation) => (f.metiers.length ? f.metiers.map(nomMetier).join(' ; ') : 'Tous les métiers')
export const nombreFormations = (n: number) => `${n} formation${n > 1 ? 's' : ''}`

/** Ce que l'état ne dit pas : jusqu'à quand répondre, ou jusqu'à quand elle dure. */
export function precision(f: Formation): string {
  if (f.etat === 'ouvert' && f.date_limite) return `Répondre avant le ${formaterDate(f.date_limite)}`
  if (f.etat === 'bientot') return 'Inscriptions pas encore ouvertes'
  if (f.etat === 'en_cours' && f.fin_le) return `Jusqu'au ${formaterDate(f.fin_le)}`
  return ''
}
