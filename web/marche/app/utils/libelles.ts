export const CATEGORIES: Record<string, string> = {
  'premiers-soins': 'Premiers soins', mesure: 'Mesure', bebe: 'Bébé', hygiene: 'Hygiène', naturel: 'Naturel',
  'materiel-pro': 'Matériel pro', tenues: 'Tenues', papeterie: 'Papeterie', maison: 'Maison',
}
export const TYPES_BOUTIQUE: Record<string, string> = {
  pharmacie: 'Pharmacie', materiel: 'Matériel médical', nature: 'Produits naturels', epicerie: 'Épicerie', autre: 'Autre boutique',
}
export const PAIEMENTS: Record<string, string> = {
  especes: 'Espèces', orange_money: 'Orange Money', moov_money: 'Moov Money',
}

/** « 12500 » devient « 12 500 F » : court, pour les cartes et les boutons. */
export const prixF = (montant: number) => formaterFcfa(montant).replace('FCFA', 'F')
export const pluriel = (n: number, mot: string) => `${n} ${mot}${n > 1 ? 's' : ''}`
/** Une erreur trouvée sur l'écran, de la même forme que celles de l'API (voir messageErreur). */
export const refus = (detail: string) => Object.assign(new Error(detail), { data: { detail } })

export const SIGNALEMENTS: Record<string, string> = {
  medicament: 'C\'est un médicament', promesse: 'Il promet de guérir', trompeur: 'Photo ou prix trompeur', interdit: 'Produit dangereux ou interdit',
}
export const JOURS = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche']

/** WhatsApp avec un message déjà écrit : la personne choisit à qui l'envoyer, ou le relit. */
export const lienWhatsApp = (texte: string, telephone = '') =>
  `https://wa.me/${telephone.replace(/\D/g, '')}?text=${encodeURIComponent(texte)}`

/** « 4,6 ». */
export const formaterNote = (note: number) => note.toLocaleString('fr-FR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
/** Bibou n'a pas de photo de cet article : son mannequin le porte (image composée par l'API). */
export const estIllustration = (photo: string) => photo.startsWith('/api/v1/mannequin/')
/** « 1 000 F », ou « de 500 F à 1 500 F » selon la zone. */
export function fraisLivraison(b: { frais_livraison: number, zones_livraison: { prix: number }[] }): string {
  const prix = b.zones_livraison.length ? b.zones_livraison.map(z => z.prix) : [b.frais_livraison]
  const [bas, haut] = [Math.min(...prix), Math.max(...prix)]
  if (!haut) return 'offerte'
  return bas === haut ? prixF(bas) : `de ${prixF(bas)} à ${prixF(haut)}, selon la zone`
}
/** « 8 h à 21 h, fermé le dimanche » ; vide si la boutique n'a rien dit. */
export function texteHoraires(b: { horaires: string, ouvre_a: string, ferme_a: string, jours_fermes: number[] }): string {
  const heure = (h: string) => `${Number(h.slice(0, 2))} h${h.endsWith('00') ? '' : ` ${h.slice(3)}`}`
  const fermes = b.jours_fermes.map(j => `le ${JOURS[j]!.toLowerCase()}`).join(', ')
  const reglees = b.ouvre_a ? `${heure(b.ouvre_a)} à ${heure(b.ferme_a)}${fermes ? `, fermé ${fermes}` : ''}` : ''
  return [reglees, b.horaires].filter(Boolean).join('. ')
}
