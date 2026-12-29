// Interface des prestations aux structures de santé : pages publiques (l'offre, la demande) et
// espace de l'équipe (demandes, contrats, tournée, partenaires, relevés). Aux couleurs de Yasal
// Santé, la marque mère : la charte commune s'applique telle quelle.
import { createHash } from 'node:crypto'
import { readdir, readFile, writeFile } from 'node:fs/promises'
import { join, relative, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

/** /sw.js : la tournée sans réseau (sw/modele.js), avec la liste des fichiers de cette construction. */
async function ecrireServiceWorker(dossierPublic: string) {
  const entrees = await readdir(dossierPublic, { recursive: true, withFileTypes: true })
  const fichiers = entrees
    .filter(f => f.isFile())
    .map(f => `/${relative(dossierPublic, join(f.parentPath, f.name)).split(sep).join('/')}`)
    // La dernière version publiée se relit toujours ; les licences ne servent pas à l'écran.
    .filter(chemin => chemin !== '/sw.js' && chemin !== '/_nuxt/builds/latest.json' && !chemin.endsWith('.txt'))
    .sort()
  const modele = await readFile(fileURLToPath(new URL('./sw/modele.js', import.meta.url)), 'utf8')
  const version = createHash('sha256').update(modele).update(fichiers.join('\n')).digest('hex').slice(0, 12)
  await writeFile(
    join(dossierPublic, 'sw.js'),
    modele.replace('__VERSION__', () => version).replace('__FICHIERS__', () => JSON.stringify(fichiers)),
  )
}

export default defineNuxtConfig({
  compatibilityDate: '2026-11-01',
  extends: ['../charte'],
  devtools: { enabled: false },
  css: [fileURLToPath(new URL('./app/assets/css/prestations.css', import.meta.url))],
  runtimeConfig: {
    // Adresse de l'API vue depuis le serveur Nuxt (réseau interne en production).
    apiPrestationsInterne: '',
    public: {
      // « Voir comme » (docs/simulation.md) : le nom de ce site dans socle/personnages.py.
      outil: 'prestations',
      nomMarque: 'Yasal Santé',
      // « true » sur un site d'essai : un bandeau le dit sur chaque page (CharteBandeauEssai).
      siteEssai: '',
      apiPrestations: 'http://localhost:8003',
      apiComptes: 'http://localhost:8001',
      // La boutique Bibou : tenues de l'équipe, « À vos couleurs », mot de passe oublié.
      siteBoutique: 'http://localhost:3000',
      whatsapp: '', // format international sans « + » (ex. 22376000000)
    },
  },
  hooks: {
    'nitro:build:public-assets': nitro => ecrireServiceWorker(nitro.options.output.publicDir),
  },
  app: {
    head: {
      htmlAttrs: { lang: 'fr' },
      titleTemplate: '%s – Yasal Santé',
      meta: [
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        { name: 'theme-color', content: '#177a4a' },
        {
          name: 'description',
          content: 'Yasal Santé, services aux structures de santé au Mali : entretien du linge (tenues, draps, alèses) avec collecte, lavage par des blanchisseries partenaires et retour compté.',
        },
        { property: 'og:site_name', content: 'Yasal Santé' },
      ],
      link: [
        { rel: 'icon', href: '/favicon.ico', sizes: '48x48' },
        { rel: 'apple-touch-icon', href: '/marque/yasal-sante-icone.png' },
      ],
    },
  },
})
