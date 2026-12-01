/** Lire une liste de bénévoles collée depuis un tableur, ou un fichier CSV.
 *
 * Colonnes, dans cet ordre si la première ligne n'est pas un en-tête : prénom, nom, téléphone,
 * zone, équipe, disponibilités, rôle. Avec un en-tête, les colonnes sont reconnues par leur nom
 * et peuvent être dans un autre ordre. Le contrôle de chaque ligne se fait sur le serveur. */

export interface LigneImport {
  prenom: string
  nom: string
  telephone: string
  zone: string
  equipe: string
  disponibilites: string
  role: string
}

const CHAMPS: (keyof LigneImport)[] = ['prenom', 'nom', 'telephone', 'zone', 'equipe', 'disponibilites', 'role']
const TITRES: [RegExp, keyof LigneImport][] = [
  [/^pr[ée]noms?$/, 'prenom'], [/^noms?( de famille)?$/, 'nom'],
  [/^(t[ée]l[ée]phone|t[ée]l\.?|num[ée]ro|contact|mobile)$/, 'telephone'],
  [/^(zone|quartier|localit[ée]|commune)$/, 'zone'], [/^[ée]quipe$/, 'equipe'],
  [/^disponibilit[ée]s?$/, 'disponibilites'], [/^(r[ôo]le|fonction)$/, 'role'],
]

/** Découpe une ligne en cellules ; un champ entre guillemets peut contenir le séparateur. */
function cellules(ligne: string, separateur: string): string[] {
  const resultat: string[] = []
  let courant = ''
  let entreGuillemets = false
  for (let i = 0; i < ligne.length; i++) {
    const c = ligne[i]!
    if (entreGuillemets) {
      if (c === '"' && ligne[i + 1] === '"') { courant += '"'; i++ }
      else if (c === '"') entreGuillemets = false
      else courant += c
    } else if (c === '"' && !courant) entreGuillemets = true
    else if (c === separateur) { resultat.push(courant); courant = '' }
    else courant += c
  }
  resultat.push(courant)
  return resultat.map(v => v.trim())
}

export function lireListe(texte: string): { lignes: LigneImport[]; entete: boolean } {
  const brutes = texte.replace(/^﻿/, '').split(/\r?\n/).filter(l => l.trim())
  if (!brutes.length) return { lignes: [], entete: false }
  const separateur = brutes.some(l => l.includes('\t')) ? '\t' : brutes.some(l => l.includes(';')) ? ';' : ','
  const tableau = brutes.map(l => cellules(l, separateur))
  const premiere = tableau[0]!.map(v => v.toLowerCase())
  const reconnues = premiere.map(titre => TITRES.find(([motif]) => motif.test(titre))?.[1] ?? null)
  const entete = reconnues.filter(Boolean).length >= 2
  const colonnes = entete ? reconnues : CHAMPS.map(c => c as keyof LigneImport | null)
  const lignes = tableau.slice(entete ? 1 : 0).map((valeurs) => {
    const ligne: LigneImport = { prenom: '', nom: '', telephone: '', zone: '', equipe: '', disponibilites: '', role: '' }
    colonnes.forEach((champ, i) => {
      if (champ && valeurs[i]) ligne[champ] = valeurs[i]!.slice(0, 200)
    })
    return ligne
  })
  return { lignes, entete }
}
