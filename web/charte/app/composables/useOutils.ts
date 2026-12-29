/**
 * Tous les outils de Yasal Santé, dits par ce que la personne vient y faire. Les adresses suivent le
 * domaine commun (NUXT_PUBLIC_DOMAINE) ; sans lui, la liste est vide et rien ne s'affiche.
 */
export type Outil = 'boutique' | 'marche' | 'prestations' | 'campagnes' | 'formation' | 'professionnels' | 'annuaire'

const OUTILS: { cle: Outil, nom: string, pour: string }[] = [
  { cle: 'annuaire', nom: 'Trouver un soin', pour: 'Les centres de santé de Bamako' },
  { cle: 'boutique', nom: 'Bibou', pour: 'Tenues brodées et papeterie' },
  { cle: 'marche', nom: 'Le marché Yasal', pour: 'Les boutiques santé du quartier' },
  { cle: 'formation', nom: 'Formation', pour: 'Réviser quand on étudie la santé' },
  { cle: 'professionnels', nom: 'Yasal Santé Pro', pour: 'Emplois et échanges entre soignants' },
  { cle: 'campagnes', nom: 'Yasal Campagnes', pour: 'Sensibilisation et bénévoles' },
  { cle: 'prestations', nom: 'Linge et studio', pour: 'Services aux structures de santé' },
]

export function useOutils() {
  const domaine = String(useRuntimeConfig().public.domaine || '')
  const adresse = (cle: Outil) => (domaine ? `https://${cle}.${domaine}` : '')
  return { outils: domaine ? OUTILS.map(o => ({ ...o, url: adresse(o.cle) })) : [], adresse, racine: domaine ? `https://${domaine}` : '' }
}
