// La boutique de la communauté Yasal Santé : plusieurs vendeurs, dont Bibou. Sur le web et dans
// Telegram (mini-app, page /telegram).
import { fileURLToPath } from 'node:url'

export default defineNuxtConfig({
  compatibilityDate: '2026-11-01',
  extends: ['../charte'],
  devtools: { enabled: false },
  css: [fileURLToPath(new URL('./app/assets/css/marche.css', import.meta.url))],
  runtimeConfig: {
    // Adresse de l'API vue depuis le serveur Nuxt (réseau interne en production).
    apiMarcheInterne: '',
    // La boutique s'ouvre aussi dans Telegram sur le web, dans un cadre de ce site.
    cadresParents: 'https://web.telegram.org',
    public: {
      // « Voir comme » (docs/simulation.md) : le nom de ce site dans socle/personnages.py.
      outil: 'marche',
      // « true » sur un site d'essai : un bandeau le dit sur chaque page (CharteBandeauEssai).
      siteEssai: '',
      apiMarche: 'http://localhost:8007',
      apiComptes: 'http://localhost:8001',
      // Bibou : conditions du compte commun ; ses photos s'affichent aussi ici.
      siteBoutique: 'http://localhost:3000',
      apiBoutique: 'http://localhost:8002',
    },
  },
  app: {
    head: {
      htmlAttrs: { lang: 'fr' },
      titleTemplate: '%s – Le marché Yasal',
      meta: [
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        { name: 'theme-color', content: '#181e5c' },
        {
          name: 'description',
          content: 'Les boutiques santé du quartier, livrées chez vous : premiers soins, hygiène, bébé, matériel et produits naturels.',
        },
      ],
      link: [
        { rel: 'icon', href: '/favicon.ico', sizes: '48x48' },
        { rel: 'apple-touch-icon', href: '/marque/yasal-sante-icone.png' },
      ],
    },
  },
})
