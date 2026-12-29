// Interface de Yasal Santé Pro : l'espace du professionnel de santé (vérification du diplôme,
// emplois, formations, canal privé) et celui de l'équipe. Aux couleurs de Yasal Santé, la marque
// mère.
import { fileURLToPath } from 'node:url'

export default defineNuxtConfig({
  compatibilityDate: '2026-11-01',
  extends: ['../charte'],
  devtools: { enabled: false },
  css: [fileURLToPath(new URL('./app/assets/css/professionnels.css', import.meta.url))],
  runtimeConfig: {
    // Adresse de l'API vue depuis le serveur Nuxt (réseau interne en production) : le catalogue public.
    apiProfessionnelsInterne: '',
    public: {
      // « Voir comme » (docs/simulation.md) : le nom de ce site dans socle/personnages.py.
      outil: 'professionnels',
      // « true » sur un site d'essai : un bandeau le dit sur chaque page (CharteBandeauEssai).
      siteEssai: '',
      apiProfessionnels: 'http://localhost:8006',
      apiComptes: 'http://localhost:8001',
      // Bibou : conditions d'utilisation et suppression du compte commun.
      siteBoutique: 'http://localhost:3000',
    },
  },
  app: {
    head: {
      htmlAttrs: { lang: 'fr' },
      titleTemplate: '%s – Yasal Santé Pro',
      meta: [
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        { name: 'theme-color', content: '#177a4a' },
        {
          name: 'description',
          content: 'Yasal Santé Pro : offres d\'emploi, formations continues et échanges entre professionnels de santé au diplôme vérifié.',
        },
      ],
      link: [
        { rel: 'icon', href: '/favicon.ico', sizes: '48x48' },
        { rel: 'apple-touch-icon', href: '/marque/yasal-sante-icone.png' },
      ],
    },
  },
})
