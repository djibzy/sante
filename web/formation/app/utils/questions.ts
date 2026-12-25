import type { QuestionSaisie, QuestionSerie } from '~/types/formation'

/** Une question se saisit de la même façon dans l'éditeur de l'équipe, dans la proposition d'un
 * étudiant et dans un tableau importé (CSV). L'API refait tous ces contrôles. */
export const questionVierge = (): QuestionSaisie => ({ enonce: '', choix: ['', '', '', ''], bonnes: [], explication: '' })

/** Celle d'un exercice, avec ce que seule l'équipe y ajoute. */
export const questionSerie = (q?: Partial<QuestionSerie>): QuestionSerie => {
  const v = { ...questionVierge(), ...q }
  return {
    enonce: v.enonce, choix: [...v.choix], bonnes: [...v.bonnes], explication: v.explication, theme: v.theme ?? '', cas: v.cas ?? '',
    image_id: v.image_id ?? null, image_description: v.image_description ?? '', audio_id: v.audio_id ?? null,
    audio_bambara_id: v.audio_bambara_id ?? null, fiche_id: v.fiche_id ?? null,
  }
}

/** Les choix laissés vides ne partent pas ; les bonnes réponses suivent le nouveau rang. */
export function nettoyerQuestion<T extends QuestionSaisie>(q: T): T {
  const gardes = q.choix.map((texte, i) => ({ texte: texte.trim(), i })).filter(c => c.texte)
  return {
    ...q, enonce: q.enonce.trim(), explication: q.explication.trim(),
    choix: gardes.map(c => c.texte),
    bonnes: gardes.flatMap((c, rang) => (q.bonnes.includes(c.i) ? [rang] : [])),
  }
}

/** Ce qui manque à une question nettoyée ; vide si elle est complète. */
export function problemeQuestion(q: QuestionSaisie & Partial<QuestionSerie>): string {
  if (q.enonce.length < 5) return 'écrivez la question.'
  if (q.choix.length < 2) return 'écrivez au moins deux choix.'
  if (new Set(q.choix).size !== q.choix.length) return 'deux choix sont identiques.'
  if (!q.bonnes.length) return 'cochez la bonne réponse.'
  if (q.image_id && (q.image_description ?? '').trim().length < 3) return 'décrivez l\'image, pour qui ne la voit pas.'
  return ''
}

/** Les lignes d'un tableau CSV ; un champ entre guillemets peut contenir séparateur et retours. */
function lignesCsv(texte: string): string[][] {
  const contenu = texte.replace(/^\uFEFF/, '')
  const titres = contenu.split(/\r?\n/, 1)[0]!
  const separateur = ['\t', ';', ','].find(s => titres.includes(s)) ?? ';'
  const lignes: string[][] = [[]]
  let courant = ''
  let entreGuillemets = false
  const finir = () => { lignes.at(-1)!.push(courant.trim()); courant = '' }
  for (let i = 0; i < contenu.length; i++) {
    const c = contenu[i]!
    if (entreGuillemets) {
      if (c === '"' && contenu[i + 1] === '"') { courant += '"'; i++ }
      else if (c === '"') entreGuillemets = false
      else courant += c
    } else if (c === '"' && !courant) entreGuillemets = true
    else if (c === separateur) finir()
    else if (c === '\n') { finir(); lignes.push([]) }
    else courant += c
  }
  finir()
  return lignes.filter(l => l.some(Boolean))
}

/** Lit un tableau de questions : colonnes « question », « choix 1 » à « choix 6 », « bonnes »
 * (numéros des bons choix, « 2 » ou « 1 3 ») et « explication », dans n'importe quel ordre. */
export function lireQuestions(texte: string): { questions: QuestionSaisie[], problemes: string[] } {
  const [titres = [], ...lignes] = lignesCsv(texte)
  const noms = titres.map(t => t.toLowerCase())
  const colonne = (motif: RegExp) => noms.findIndex(n => motif.test(n))
  const enonce = colonne(/^(question|[ée]nonc[ée])s?$/)
  const bonnes = colonne(/^(bonnes?|r[ée]ponses?)( r[ée]ponses?)?$/)
  const explication = colonne(/^explications?$/)
  const choix = [1, 2, 3, 4, 5, 6].map(n => colonne(new RegExp(`^choix ?${n}$`)))
  if (enonce < 0 || bonnes < 0 || choix[0]! < 0) {
    return { questions: [], problemes: ['La première ligne doit garder les titres du modèle : question, choix 1, choix 2, bonnes, explication.'] }
  }
  const questions: QuestionSaisie[] = []
  const problemes: string[] = []
  lignes.forEach((ligne, n) => {
    const numeros = (ligne[bonnes] ?? '').match(/\d+/g)?.map(v => Number(v) - 1) ?? []
    const question = nettoyerQuestion({
      enonce: ligne[enonce] ?? '', choix: choix.map(c => ligne[c] ?? ''), bonnes: numeros,
      explication: ligne[explication] ?? '',
    })
    const probleme = numeros.some(i => !ligne[choix[i] ?? -1])
      ? 'le numéro d\'une bonne réponse ne correspond à aucun choix.'
      : problemeQuestion(question).replace('cochez', 'indiquez le numéro de')
    if (probleme) problemes.push(`Ligne ${n + 2} : ${probleme}`)
    else questions.push(question)
  })
  return { questions, problemes }
}

/** Le texte d'un fichier : UTF-8, sinon l'encodage de Windows (CSV enregistré par Excel). */
export async function lireFichierTexte(fichier: File): Promise<string> {
  const octets = await fichier.arrayBuffer()
  try {
    return new TextDecoder('utf-8', { fatal: true }).decode(octets)
  } catch {
    return new TextDecoder('windows-1252').decode(octets)
  }
}

/** L'exercice d'un staff, prêt à partir, ou ce qui lui manque. Des questions toutes vides : aucun exercice. */
export function exerciceStaff(saisies: QuestionSaisie[]): { questions: QuestionSaisie[], probleme: string } {
  const questions = saisies.map(nettoyerQuestion)
  if (questions.every(q => !q.enonce && !q.choix.length)) return { questions: [], probleme: '' }
  const n = questions.findIndex(q => problemeQuestion(q))
  return { questions, probleme: n < 0 ? '' : `Question ${n + 1} : ${problemeQuestion(questions[n]!)}` }
}

/** L'équipe a retiré la question pendant qu'on y répondait. */
export const estRetiree = (e: unknown) =>
  (e as { status?: number }).status === 409 && messageErreur(e).includes('retirée')
