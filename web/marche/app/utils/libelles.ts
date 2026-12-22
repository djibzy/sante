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
