import type { Disponibilite } from '~/types/catalogue'

/**
 * Phrase de stock d'un article vendu tel quel, sous le choix de la taille. Toujours le vrai
 * stock (l'API ne donne le nombre qu'à partir de 5 pièces ou moins) ; épuisé, l'article reste
 * commandable avec son délai de réapprovisionnement.
 */
export function phraseDisponibilite(
  disponibilite: Disponibilite | null | undefined,
  restant: number | null | undefined,
  delaiJours: number,
  precision = '',
): string | null {
  if (disponibilite === 'en_stock') return 'En stock : prêt dès demain.'
  if (disponibilite === 'peu') return `Plus que ${restant} en stock${precision} : prêt dès demain.`
  if (disponibilite === 'epuise') return `Épuisé${precision} pour le moment : disponible sous ${delaiJours} jours.`
  return null
}

/** Lien WhatsApp « prévenez-moi » pour un article épuisé : l'équipe répond à la main. */
export function lienPrevenir(numero: string, nom: string, precision: string | null, reference: string): string {
  const choix = precision ? ` (${precision})` : ''
  const texte = `Bonjour Bibou, prévenez-moi quand cet article sera de retour en stock : ${nom}${choix}. Référence : ${reference}.`
  return `https://wa.me/${numero}?text=${encodeURIComponent(texte)}`
}
