// Le calcul du guide des symptômes : des règles lisibles, dans le téléphone, sans rien envoyer.
import { FORMES, PAS_FORMES } from './corps-formes.ts'
import { CONSEILS_CORPULENCE, DANGERS, MAJEURS, SYMPTOMES, ZONES } from './symptomes-contenu.ts'
import type { Age, Condition, Corpulence, Grossesse, Niveau, Sexe, Symptome, Zone } from './symptomes-contenu.ts'

export interface Profil { age: Age, sexe: Sexe, grossesse: Grossesse, corpulence: Corpulence }
export interface Orientation {
  niveau: Niveau
  /** Service à chercher dans l'annuaire, puis celui à essayer si aucun centre ne le propose. */
  services: string[]
  raisons: string[]
}

const RANG: Record<Niveau, number> = { semaine: 0, jour: 1, urgence: 2 }
const plusHaut = (a: Niveau, b: Niveau): Niveau => (RANG[b] > RANG[a] ? b : a)

export const peutEtreEnceinte = (p: Profil) =>
  p.sexe === 'femme' && ['ado', 'adulte'].includes(p.age) && p.grossesse !== 'non'

export const concerne = (c: Condition, p: Profil) =>
  (!c.ages || c.ages.includes(p.age)) && (!c.sexe || c.sexe === p.sexe) && (!c.enceinte || peutEtreEnceinte(p))

export const dangersPour = (p: Profil) => DANGERS.filter(d => concerne(d, p))
export const symptomesPour = (p: Profil, zone: Zone) => SYMPTOMES.filter(s => s.zones.includes(zone) && concerne(s, p))
export const signesPour = (p: Profil, s: Symptome) => s.signes.filter(x => concerne(x, p))

/** Avant 18 ans, la zone intime ne se touche pas sur le corps ; elle garde une entrée sans détail. */
export const intimeSurLeCorps = (p: Profil) => MAJEURS.includes(p.age)
export const nomZone = (zone: Zone, p: Profil) =>
  zone === 'intime' && !intimeSurLeCorps(p) ? 'Un endroit intime' : ZONES.find(z => z.code === zone)!.nom

const ENFANTS: Age[] = ['nourrisson', 'petit', 'enfant']
export const conseilCorpulence = (p: Profil) =>
  CONSEILS_CORPULENCE[p.corpulence]?.[ENFANTS.includes(p.age) ? 'enfant' : 'adulte']

export const orienterDanger = (signes: string[]): Orientation =>
  ({ niveau: 'urgence', services: ['urgences', 'consultation'], raisons: signes })

/** `coches` : les signes cochés, par leur texte. Un signe inconnu est refusé plutôt qu'ignoré. */
export function orienter(p: Profil, s: Symptome, coches: string[], tresFort: boolean): Orientation {
  let niveau = s.base
  const raisons = [s.nom]
  for (const texte of coches) {
    const signe = s.signes.find(x => x.texte === texte)
    if (!signe) throw new Error(`Signe inconnu : ${texte}`)
    niveau = plusHaut(niveau, signe.niveau)
    raisons.push(texte)
  }
  if (tresFort) {
    niveau = plusHaut(niveau, s.fort ?? 'jour')
    raisons.push('Très forte douleur ou gêne')
  }
  // Chez un petit enfant, une femme enceinte ou une personne âgée, un mal s'aggrave plus vite.
  if (['nourrisson', 'petit'].includes(p.age)) {
    niveau = plusHaut(niveau, 'jour')
    raisons.push('Petit enfant')
  }
  if (p.age === 'aine') {
    niveau = plusHaut(niveau, 'jour')
    raisons.push('65 ans ou plus')
  }
  // La malnutrition affaiblit : un jeune enfant très maigre avec un autre problème part aux urgences.
  if (p.corpulence === 'tres-maigre') {
    const fragile = p.age === 'nourrisson' || (['petit', 'enfant'].includes(p.age) && (coches.length > 0 || tresFort || !!s.siEnfantMaigre))
    niveau = plusHaut(niveau, fragile ? 'urgence' : 'jour')
    raisons.push('Très maigre')
  }
  if (p.corpulence === 'obese') {
    niveau = plusHaut(niveau, s.siObese ?? 'semaine')
    raisons.push('Obésité')
  }
  if (p.corpulence === 'forte') raisons.push('Du poids en trop')
  if (p.age === 'nourrisson' && s.code === 'fievre') niveau = 'urgence'
  const enceinte = peutEtreEnceinte(p)
  if (enceinte) {
    niveau = plusHaut(niveau, s.siEnceinte ?? 'jour')
    raisons.push(p.grossesse === 'oui' ? 'Grossesse' : 'Grossesse possible')
  }

  let service: string = s.service
  if (service === 'consultation' && ENFANTS.includes(p.age)) service = 'enfants'
  else if (service === 'consultation' && enceinte && p.grossesse === 'oui') service = 'maternite'
  if (niveau === 'urgence') service = 'urgences'
  return { niveau, services: [...new Set([service, 'consultation'])], raisons }
}

/** De combien un point du corps (image de 600 × 1200) s'écarte pour suivre une autre corpulence. */
export function suivreCorps(x: number, y: number, corpulence: Corpulence): number {
  const forme = FORMES[corpulence]
  if (!forme) return x
  const ligne = Math.min(y / PAS_FORMES, forme.length - 1.001)
  const colonne = Math.min(Math.abs(x - 300) / PAS_FORMES, forme[0]!.length - 1.001)
  const [l, c] = [Math.floor(ligne), Math.floor(colonne)]
  const en = (i: number) => forme[i]![c]! + (forme[i]![c + 1]! - forme[i]![c]!) * (colonne - c)
  const ecart = en(l) + (en(l + 1) - en(l)) * (ligne - l)
  return Math.round(x) + Math.sign(x - 300) * Math.round(ecart)
}
