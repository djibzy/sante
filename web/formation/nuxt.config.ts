// Interface de Formation : l'espace de l'étudiant (promotion, exercices, quiz, classement) et
// celui de l'équipe (promotions, questions, relecture, publication). Aux couleurs de Yasal
// Santé, la marque mère.
import { createHash } from 'node:crypto'
import { readdir, readFile, writeFile } from 'node:fs/promises'
import { join, relative, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

/** Écrit /sw.js (exercices hors ligne) avec la liste des fichiers de cette construction. */
async function ecrireServiceWorker(dossierPublic: string) {
  const entrees = await readdir(dossierPublic, { recursive: true, withFileTypes: true })
  const fichiers = entrees
    .filter(f => f.isFile())
    .map(f => `/${relative(dossierPublic, join(f.parentPath, f.name)).split(sep).join('/')}`)
    // La dernière version publiée se relit toujours ; le modèle de tableau ne sert qu'à l'équipe.
    .filter(chemin => !['/sw.js', '/_nuxt/builds/latest.json', '/modele-questions.csv'].includes(chemin) && !chemin.startsWith('/.well-known/'))
    .sort()
  const modele = await readFile(fileURLToPath(new URL('./sw/modele.js', import.meta.url)), 'utf8')
  const version = createHash('sha256').update(modele).update(fichiers.join('\n')).digest('hex').slice(0, 12)
  await writeFile(
    join(dossierPublic, 'sw.js'),
    modele.replace('__FORMATION_VERSION__', () => version).replace('__FORMATION_FICHIERS__', () => JSON.stringify(fichiers)),
  )
}

export default defineNuxtConfig({
  compatibilityDate: '2026-11-01',
  extends: ['../charte'],
  devtools: { enabled: false },
  css: [fileURLToPath(new URL('./app/assets/css/formation.css', import.meta.url))],
  runtimeConfig: {
    // L'espace étudiants s'ouvre aussi dans Telegram (mini-app, page /telegram).
    cadresParents: 'https://web.telegram.org',
    public: {
      // « Voir comme » (docs/simulation.md) : le nom de ce site dans socle/personnages.py.
      outil: 'formation',
      // « true » sur un site d'essai : un bandeau le dit sur chaque page (CharteBandeauEssai).
      siteEssai: '',
      apiFormation: 'http://localhost:8005',
      apiComptes: 'http://localhost:8001',
      // Bibou : conditions d'utilisation et suppression du compte commun.
      siteBoutique: 'http://localhost:3000',
    },
  },
  hooks: {
    'nitro:build:public-assets': nitro => ecrireServiceWorker(nitro.options.output.publicDir),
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
