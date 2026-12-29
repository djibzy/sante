// Ce qui manque encore aux textes juridiques. Le public lit des phrases complètes, sans crochets ni
// annonce fausse ; l'équipe seule voit cette liste (RappelJuridique). Une fois l'information
// connue, l'écrire dans la page et retirer sa ligne ici.
export interface MentionManquante { quoi: string, pages: ('/mentions-legales' | '/confidentialite' | '/conditions')[] }

export const NOMS_TEXTES = {
  '/mentions-legales': 'Mentions légales',
  '/confidentialite': 'Confidentialité',
  '/conditions': 'Conditions de vente',
} as const

export const MENTIONS_MANQUANTES: MentionManquante[] = [
  { quoi: 'La forme juridique de Yasal Santé et son capital', pages: ['/mentions-legales', '/confidentialite'] },
  { quoi: 'L\'adresse du siège à Bamako', pages: ['/mentions-legales', '/confidentialite'] },
  { quoi: 'Le numéro RCCM', pages: ['/mentions-legales', '/confidentialite'] },
  { quoi: 'Le NIF', pages: ['/mentions-legales', '/confidentialite'] },
  { quoi: 'Le nom et la fonction du directeur de la publication', pages: ['/mentions-legales'] },
  { quoi: 'Une adresse de courriel de contact', pages: ['/mentions-legales', '/confidentialite'] },
  { quoi: 'L\'hébergeur du site : nom, adresse et pays', pages: ['/mentions-legales', '/confidentialite'] },
  { quoi: 'Le numéro de récépissé de la déclaration à l\'APDP', pages: ['/mentions-legales'] },
  { quoi: 'Le régime de TVA', pages: ['/conditions'] },
]
