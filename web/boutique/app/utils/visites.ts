/**
 * Nom d'une page pour le compteur de visites (boutique.frequentation) : jamais l'adresse entière,
 * qui peut porter une recherche ou une clé de suivi. Vide : page de l'équipe, pas comptée.
 */
const PAR_DEBUT: [string, string][] = [
  ['/tenues-medicales', 'catalogue'], ['/rayons', 'catalogue'], ['/metiers', 'catalogue'], ['/univers', 'catalogue'],
  ['/collection', 'catalogue'], ['/nouveautes', 'catalogue'], ['/promotions', 'catalogue'],
  ['/recherche', 'recherche'], ['/explorer', 'explorer'], ['/ma-photo', 'explorer'], ['/composer', 'composer'], ['/offrir', 'offrir'],
  ['/broderie', 'broderie'], ['/commande-equipe', 'commande-equipe'], ['/a-vos-couleurs', 'a-vos-couleurs'],
  ['/guide-des-tailles', 'guide-des-tailles'], ['/questions-frequentes', 'questions-frequentes'], ['/conseils', 'conseils'],
  ['/devis', 'devis'], ['/contact', 'contact'], ['/favoris', 'favoris'], ['/panier', 'panier'], ['/commande', 'commande'],
  ['/suivi', 'suivi'], ['/payer', 'suivi'],
  ['/mon-compte', 'compte'], ['/mes-commandes', 'compte'], ['/connexion', 'compte'], ['/inscription', 'compte'], ['/mot-de-passe-oublie', 'compte'],
]

export const espaceDeTravail = (chemin: string) => /^\/(gestion|atelier|partenaire)(\/|$)/.test(chemin)

export function pageComptee(chemin: string): string | null {
  if (espaceDeTravail(chemin)) return null
  if (chemin === '/') return 'accueil'
  const fiche = /^\/produits\/([a-z0-9-]+)\/?$/.exec(chemin)
  if (fiche) return `produit:${fiche[1]}`
  return PAR_DEBUT.find(([debut]) => chemin === debut || chemin.startsWith(`${debut}/`))?.[1] ?? 'autre'
}
