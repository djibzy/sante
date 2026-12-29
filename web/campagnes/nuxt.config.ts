// Interface de Campagnes : préparer, coordonner et mesurer une campagne de sensibilisation.
// Une page d'accueil publique ; tout le reste demande le compte commun et un rôle donné dans
// Campagnes (propriétaire, direction, responsable des bénévoles, bénévole, partenaire). Aux
// couleurs de Yasal Santé : la charte commune s'applique telle quelle.
import { fileURLToPath } from 'node:url'

export default defineNuxtConfig({
  compatibilityDate: '2026-11-01',
  extends: ['../charte'],
  devtools: { enabled: false },
  css: [fileURLToPath(new URL('./app/assets/css/campagnes.css', import.meta.url))],
  runtimeConfig: {
    // Adresse de l'API vue depuis le serveur Nuxt (réseau interne en production) : l'aperçu des liens partagés.
    apiCampagnesInterne: '',
    public: {
      // « Voir comme » (docs/simulation.md) : le nom de ce site dans socle/personnages.py.
      outil: 'campagnes',
      nomMarque: 'Yasal Santé',
      // « true » sur un site d'essai : un bandeau le dit sur chaque page (CharteBandeauEssai).
      siteEssai: '',
      apiCampagnes: 'http://localhost:8004',
      apiComptes: 'http://localhost:8001',
      // L'API de la boutique Bibou, si elle est en service : supprimer son compte depuis
      // Campagnes y efface aussi ses données (vide : la boutique n'est pas prévenue d'ici).
      apiBoutique: '',
      // Celle de Formation, de même : ses inscriptions, ses réponses et ses notes.
      apiFormation: '',
      // Celle des Professionnels, de même : la fiche, les photos du diplôme et les messages.
      apiProfessionnels: '',
      // Celle du marché (boutique de la communauté) : ses commandes et sa boutique de vendeur.
      apiMarche: '',
      // La boutique Bibou porte les conditions du compte commun.
      siteBoutique: 'http://localhost:3000',
      // « true » une fois la notice et la page de confidentialité validées par un juriste.
      textesJuridiquesValides: '',
    },
  },
  app: {
    head: {
      htmlAttrs: { lang: 'fr' },
      titleTemplate: '%s – Yasal Campagnes',
      meta: [
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        { name: 'theme-color', content: '#177a4a' },
        {
          name: 'description',
          content: 'Yasal Campagnes : préparer une campagne de sensibilisation, mobiliser des bénévoles, travailler avec des partenaires et mesurer ce qui a été fait, sans aucune donnée de santé.',
        },
        { property: 'og:site_name', content: 'Yasal Campagnes' },
        { name: 'apple-mobile-web-app-title', content: 'Campagnes' },
      ],
      link: [
        { rel: 'icon', href: '/favicon.ico', sizes: '48x48' },
        // Installation sur l'écran d'accueil du téléphone : nom, icônes et couleur de l'application.
        { rel: 'apple-touch-icon', href: '/apple-touch-icon.png' },
        { rel: 'manifest', href: '/site.webmanifest' },
      ],
    },
  },
})
