// Page d'accueil de Yasal Santé, à l'adresse principale du domaine : elle présente la marque mère,
// ouvre trois portes (soins, formation, information) et mène à chaque espace, qui garde sa propre adresse.
import { fileURLToPath } from 'node:url'

export default defineNuxtConfig({
  compatibilityDate: '2026-11-01',
  extends: ['../charte'],
  devtools: { enabled: false },
  css: [fileURLToPath(new URL('./app/assets/css/accueil.css', import.meta.url))],
  runtimeConfig: {
    public: {
      // « Voir comme » (docs/simulation.md) : le nom de ce site dans socle/personnages.py.
      outil: 'accueil',
      // « true » sur un site d'essai : un bandeau le dit (CharteBandeauEssai).
      siteEssai: '',
      apiComptes: 'http://localhost:8001',
      // Compte les portes ouvertes, sans suivre personne (usePassages). Vide : rien n'est compté.
      apiAnnuaire: 'http://localhost:8008',
      siteAnnuaire: 'http://localhost:3007',
      // Adresse publique de cette page, pour l'image des liens partagés (vide : pas d'image).
      siteAccueil: '',
      siteBoutique: 'http://localhost:3000',
      sitePrestations: 'http://localhost:3001',
      siteCampagnes: 'http://localhost:3002',
      siteFormation: 'http://localhost:3003',
      siteProfessionnels: 'http://localhost:3004',
      // L'espace de gestion lit chez chacun ce qui attend l'accord de la direction (pages/gestion.vue).
      apiCampagnes: 'http://localhost:8004',
      apiFormation: 'http://localhost:8005',
      apiProfessionnels: 'http://localhost:8006',
      // Sans numéro WhatsApp ou sans bot Telegram, la page ne propose pas ce contact.
      whatsapp: '',
      telegramBot: '',
    },
  },
  app: {
    head: {
      htmlAttrs: { lang: 'fr' },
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
