/**
 * Le partage d'une page publique : des liens qui ouvrent l'application de la personne, où elle
 * choisit à qui envoyer. Aucune API, aucun compte relié, rien n'est publié à sa place.
 */
export interface Partage {
  titre: string
  /** Une ligne de précision : une date, un lieu public. Jamais ce qu'une personne a saisi. */
  detail?: string
  lien: string
}

/** L'adresse d'une page sans ce qui suit « ? » ou « # » : un filtre, un jeton ou une clé n'est jamais partagé. */
export const lienPublic = (origine: string, chemin: string) => `${origine}${chemin.split(/[?#]/)[0]}`

export const messageDePartage = ({ titre, detail, lien }: Partage) => [titre, detail, lien].filter(Boolean).join('\n')

export function reseauxDePartage(p: Partage) {
  const lien = encodeURIComponent(p.lien)
  return [
    { cle: 'facebook', nom: 'Facebook', adresse: `https://www.facebook.com/sharer/sharer.php?u=${lien}` },
    { cle: 'telegram', nom: 'Telegram', adresse: `https://t.me/share/url?url=${lien}&text=${encodeURIComponent([p.titre, p.detail].filter(Boolean).join('\n'))}` },
    { cle: 'linkedin', nom: 'LinkedIn', adresse: `https://www.linkedin.com/sharing/share-offsite/?url=${lien}` },
  ] as const
}

export const lienWhatsAppDePartage = (p: Partage) => `https://wa.me/?text=${encodeURIComponent(messageDePartage(p))}`

/** Coupe un texte en lignes qui tiennent dans la largeur ; la dernière finit par « … » s'il en reste. */
export function enLignes(texte: string, tient: (ligne: string) => boolean, maximum: number): string[] {
  const lignes: string[] = []
  let ligne = ''
  for (const mot of texte.split(/\s+/).filter(Boolean)) {
    const essai = ligne ? `${ligne} ${mot}` : mot
    if (!ligne || tient(essai)) {
      ligne = essai
      continue
    }
    if (lignes.length === maximum - 1) return [...lignes, `${ligne}…`]
    lignes.push(ligne)
    ligne = mot
  }
  return ligne ? [...lignes, ligne] : lignes
}
