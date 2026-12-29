// L'annuaire des centres de santé : recherche ouverte à tous, et écran où l'équipe vérifie chaque
// fiche. Aux couleurs de Yasal Santé, la marque mère.
import { fileURLToPath } from 'node:url'

export default defineNuxtConfig({
  compatibilityDate: '2026-11-01',
  extends: ['../charte'],
  devtools: { enabled: false },
  css: [fileURLToPath(new URL('./app/assets/css/annuaire.css', import.meta.url))],
  runtimeConfig: {
    // Adresse de l'API vue depuis le serveur Nuxt (réseau interne en production).
    apiAnnuaireInterne: '',
    public: {
      // « Voir comme » (docs/simulation.md) : le nom de ce site dans socle/personnages.py.
      outil: 'annuaire',
      // « true » sur un site d'essai : un bandeau le dit sur chaque page (CharteBandeauEssai).
      siteEssai: '',
      // « true » : ouvre le guide des symptômes, s'il est relu (voir useGuideSymptomes).
      guideSymptomes: '',
      // « true » : montre la carte au public (voir useCarteOuverte).
      carteAnnuaire: '',
      apiAnnuaire: 'http://localhost:8008',
      apiComptes: 'http://localhost:8001',
      siteAccueil: 'http://localhost:3006',
      // Bibou : création du compte commun, pour l'équipe.
      siteBoutique: 'http://localhost:3000',
      // Pour qu'un centre demande sa fiche ; sans numéro, la page ne le propose pas.
      whatsapp: '',
    },
  },
  // Le fond de carte change une ou deux fois par an.
  routeRules: { '/carte/**': { headers: { 'cache-control': 'public, max-age=604800' } } },
  app: {
    head: {
      htmlAttrs: { lang: 'fr' },
      titleTemplate: '%s – Yasal Santé',
      meta: [
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        { name: 'theme-color', content: '#177a4a' },
      ],
      link: [
        { rel: 'icon', href: '/favicon.ico', sizes: '48x48' },
        { rel: 'apple-touch-icon', href: '/marque/yasal-sante-icone.png' },
      ],
    },
  },
})
