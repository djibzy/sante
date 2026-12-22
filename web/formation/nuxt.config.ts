// Interface de Formation : l'espace de l'étudiant (promotion, exercices, quiz, classement) et
// celui de l'équipe (promotions, questions, relecture, publication). Aux couleurs de Yasal
// Santé, la marque mère.
import { fileURLToPath } from 'node:url'

export default defineNuxtConfig({
  compatibilityDate: '2026-11-01',
  extends: ['../charte'],
  devtools: { enabled: false },
  css: [fileURLToPath(new URL('./app/assets/css/formation.css', import.meta.url))],
  runtimeConfig: {
    // L'espace étudiants s'ouvre aussi dans Telegram (mini-app, page /telegram).
    cadresParents: 'https://web.telegram.org',
    public: {
      // « true » sur un site d'essai : un bandeau le dit sur chaque page (CharteBandeauEssai).
      siteEssai: '',
      apiFormation: 'http://localhost:8005',
      apiComptes: 'http://localhost:8001',
      // Bibou : conditions d'utilisation et suppression du compte commun.
      siteBoutique: 'http://localhost:3000',
    },
  },
  app: {
    head: {
      htmlAttrs: { lang: 'fr' },
      titleTemplate: '%s – Yasal Santé Formation',
      meta: [
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        { name: 'theme-color', content: '#177a4a' },
        {
          name: 'description',
          content: 'Yasal Santé Formation : exercices corrigés et quiz pour les étudiants des écoles de santé, promotion par promotion.',
        },
      ],
      link: [
        { rel: 'icon', href: '/favicon.ico', sizes: '48x48' },
        { rel: 'apple-touch-icon', href: '/marque/yasal-sante-icone.png' },
      ],
    },
  },
})
