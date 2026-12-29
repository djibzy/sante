// Les règles du guide des symptômes, profil par profil : node --test essais/symptomes.test.ts
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { FORMES } from '../app/utils/corps-formes.ts'
import { AGES, CORPULENCES, SYMPTOMES, ZONES } from '../app/utils/symptomes-contenu.ts'
import type { Grossesse, Sexe } from '../app/utils/symptomes-contenu.ts'
import { dangersPour, intimeSurLeCorps, orienter, orienterDanger, signesPour, suivreCorps, symptomesPour } from '../app/utils/symptomes.ts'
import type { Profil } from '../app/utils/symptomes.ts'

const PROFILS: Profil[] = AGES.flatMap(a => (['femme', 'homme'] as Sexe[]).flatMap(sexe =>
  (sexe === 'femme' && ['ado', 'adulte'].includes(a.code) ? ['oui', 'peut-etre', 'non'] : ['non'])
    .flatMap(g => CORPULENCES.map(c => ({ age: a.code, sexe, grossesse: g as Grossesse, corpulence: c.code })))))
const adulte: Profil = { age: 'adulte', sexe: 'homme', grossesse: 'non', corpulence: 'moyenne' }
const trouver = (code: string) => {
  const s = SYMPTOMES.find(x => x.code === code)
  assert.ok(s, code)
  return s
}

test('chaque endroit propose quelque chose à chaque personne', () => {
  for (const p of PROFILS) for (const z of ZONES) assert.ok(symptomesPour(p, z.code).length, `${z.code} ${JSON.stringify(p)}`)
})

test('codes et signes uniques, services connus de l\'annuaire', () => {
  assert.equal(new Set(SYMPTOMES.map(s => s.code)).size, SYMPTOMES.length)
  const referentiel = readFileSync(new URL('../../../services/annuaire/src/annuaire/referentiel.py', import.meta.url), 'utf8')
  const connus = (code: string) => referentiel.includes(`    "${code}": Service(`)
  for (const code of ['urgences', 'consultation', 'enfants', 'maternite']) assert.ok(connus(code), code)
  for (const s of SYMPTOMES) {
    assert.ok(connus(s.service), s.service)
    assert.equal(new Set(s.signes.map(x => x.texte)).size, s.signes.length, s.code)
  }
})

test('un signe grave mène toujours aux urgences, quel que soit le reste', () => {
  assert.equal(orienterDanger(['Morsure de serpent']).services[0], 'urgences')
  for (const p of PROFILS) for (const z of ZONES) for (const s of symptomesPour(p, z.code)) {
    for (const x of signesPour(p, s)) {
      const r = orienter(p, s, [x.texte], false)
      if (x.niveau === 'urgence') assert.deepEqual([r.niveau, r.services[0]], ['urgence', 'urgences'], `${s.code} : ${x.texte}`)
      else assert.notEqual(r.niveau, 'semaine')
    }
    assert.notEqual(orienter(p, s, [], true).niveau, 'semaine', `${s.code}, très fort`)
  }
})

test('petit enfant, grossesse, 65 ans et plus : jamais « dans les prochains jours »', () => {
  for (const p of PROFILS) {
    const fragile = ['nourrisson', 'petit', 'aine'].includes(p.age) || p.grossesse !== 'non'
    if (fragile) for (const z of ZONES) for (const s of symptomesPour(p, z.code)) assert.notEqual(orienter(p, s, [], false).niveau, 'semaine', s.code)
  }
})

test('les cas que personne ne doit rater', () => {
  assert.equal(orienter({ ...adulte, age: 'nourrisson' }, trouver('fievre'), [], false).niveau, 'urgence')
  assert.equal(orienter({ ...adulte, sexe: 'femme', grossesse: 'oui' }, trouver('ventre'), [], false).niveau, 'urgence')
  assert.equal(orienter(adulte, trouver('poitrine'), [], false).niveau, 'jour')
  assert.equal(orienter(adulte, trouver('fievre'), [], false).niveau, 'jour')
  assert.deepEqual(orienter(adulte, trouver('dent'), [], false), { niveau: 'semaine', services: ['dents', 'consultation'], raisons: ['Mal de dent ou de gencive'] })
  assert.equal(orienter({ ...adulte, age: 'enfant' }, trouver('toux'), [], false).services[0], 'enfants')
  assert.equal(orienter({ ...adulte, sexe: 'femme', grossesse: 'oui' }, trouver('toux'), [], false).services[0], 'maternite')
  assert.throws(() => orienter(adulte, trouver('toux'), ['signe inventé'], false))
})

test('avant 18 ans : une seule entrée intime, sans détail, et rien à toucher sur le corps', () => {
  for (const p of PROFILS) {
    const mineur = !['adulte', 'aine'].includes(p.age)
    assert.equal(intimeSurLeCorps(p), !mineur)
    const codes = symptomesPour(p, 'intime').map(s => s.code)
    if (mineur) assert.deepEqual(codes, ['intime-mineur'])
    else assert.ok(!codes.includes('intime-mineur'))
    for (const z of ZONES) if (mineur && z.code !== 'intime') assert.ok(symptomesPour(p, z.code).every(s => !['pertes', 'rapport', 'testicule', 'violence', 'bouton-intime'].includes(s.code)))
  }
})

test('les signes de grossesse ne paraissent que si une grossesse est possible', () => {
  const lus = (p: Profil) => dangersPour(p).some(d => d.enceinte)
  assert.ok(lus({ ...adulte, sexe: 'femme', grossesse: 'peut-etre' }))
  assert.ok(!lus({ ...adulte, sexe: 'femme', grossesse: 'non' }))
  assert.ok(!lus(adulte))
})

test('la corpulence monte le niveau, ne le baisse jamais, et se dit au soignant', () => {
  const rang = ['semaine', 'jour', 'urgence']
  for (const p of PROFILS) for (const z of ZONES) for (const s of symptomesPour(p, z.code)) {
    const moyenne = orienter({ ...p, corpulence: 'moyenne' }, s, [], false).niveau
    const r = orienter(p, s, [], false)
    assert.ok(rang.indexOf(r.niveau) >= rang.indexOf(moyenne), s.code)
    if (p.corpulence === 'tres-maigre') assert.ok(r.niveau !== 'semaine' && r.raisons.includes('Très maigre'))
  }
  const niveau = (p: Partial<Profil>, code: string, coches: string[] = []) => orienter({ ...adulte, ...p }, trouver(code), coches, false).niveau
  assert.equal(niveau({ age: 'petit', corpulence: 'tres-maigre' }, 'diarrhee'), 'urgence')
  assert.equal(niveau({ age: 'petit', corpulence: 'tres-maigre' }, 'enfant-mange-pas'), 'jour')
  assert.equal(niveau({ age: 'petit', corpulence: 'tres-maigre' }, 'enfant-mange-pas', ['Fièvre, diarrhée ou vomissements']), 'urgence')
  assert.equal(niveau({ age: 'nourrisson', corpulence: 'tres-maigre' }, 'autre'), 'urgence')
  assert.equal(niveau({}, 'vertiges'), 'semaine')
  assert.equal(niveau({ corpulence: 'obese' }, 'vertiges'), 'jour')
})

test('les zones suivent le corps choisi, sans sortir de l\'image', () => {
  assert.equal(suivreCorps(390, 480, 'moyenne'), 390)
  assert.ok(suivreCorps(390, 480, 'obese') > 430 && suivreCorps(390, 480, 'tres-maigre') < 380)
  assert.equal(suivreCorps(300, 480, 'obese'), 300)
  assert.equal(suivreCorps(390, 480, 'obese') + suivreCorps(210, 480, 'obese'), 600)
  for (const c of Object.keys(FORMES)) for (let y = 0; y <= 1200; y += 40) for (let x = 0; x <= 600; x += 40) {
    const arrivee = suivreCorps(x, y, c as Profil['corpulence'])
    assert.ok(arrivee >= 0 && arrivee <= 600, `${c} ${x},${y} : ${arrivee}`)
  }
})
