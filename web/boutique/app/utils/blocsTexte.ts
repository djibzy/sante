/**
 * Texte simple d'un conseil, découpé en blocs sans jamais interpréter de HTML : « ## » ouvre un
 * intertitre, les lignes « - » forment une liste, une ligne vide sépare les paragraphes.
 */
export type Bloc =
  | { type: 'titre', texte: string }
  | { type: 'liste', elements: string[] }
  | { type: 'paragraphe', texte: string }

export function blocsTexte(corps: string): Bloc[] {
  const blocs: Bloc[] = []
  let paragraphe: string[] = []
  const fermer = () => {
    if (paragraphe.length) blocs.push({ type: 'paragraphe', texte: paragraphe.join(' ') })
    paragraphe = []
  }
  for (const brute of corps.replace(/\r\n/g, '\n').split('\n')) {
    const ligne = brute.trim()
    if (!ligne) {
      fermer()
    } else if (ligne.startsWith('## ')) {
      fermer()
      blocs.push({ type: 'titre', texte: ligne.slice(3).trim() })
    } else if (/^[-•] /.test(ligne)) {
      fermer()
      const precedent = blocs.at(-1)
      if (precedent?.type === 'liste') precedent.elements.push(ligne.slice(2).trim())
      else blocs.push({ type: 'liste', elements: [ligne.slice(2).trim()] })
    } else {
      paragraphe.push(ligne)
    }
  }
  fermer()
  return blocs
}
