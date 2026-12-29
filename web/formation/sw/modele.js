/*
 * Formation sans réseau (service worker). Écrit à la construction (nuxt.config.ts) : la liste des
 * fichiers et la version remplacent les deux marqueurs. Il ne s'installe que chez qui garde un
 * exercice sur son téléphone.
 *
 * - Fichiers de l'application (/_nuxt/), logos et polices : gardés dès l'installation.
 * - Pages : le réseau d'abord ; sans lui, « Mes exercices hors ligne ».
 * - Jamais gardé : les réponses de l'API, les pages des étudiants, les images et les sons.
 */
const VERSION = '__FORMATION_VERSION__'
const FICHIERS = __FORMATION_FICHIERS__
const COQUILLE = `formation-coquille-${VERSION}`
const HORS_LIGNE = '/hors-ligne'
const DELAI_RESEAU = 6000

self.addEventListener('install', (evenement) => {
  evenement.waitUntil((async () => {
    const cache = await caches.open(COQUILLE)
    await cache.addAll([HORS_LIGNE, ...FICHIERS])
    await self.skipWaiting()
  })())
})

self.addEventListener('activate', (evenement) => {
  evenement.waitUntil((async () => {
    for (const nom of await caches.keys()) {
      if (nom.startsWith('formation-') && nom !== COQUILLE) await caches.delete(nom)
    }
    await self.clients.claim()
  })())
})

self.addEventListener('fetch', (evenement) => {
  const requete = evenement.request
  const url = new URL(requete.url)
  if (requete.method !== 'GET' || url.origin !== self.location.origin || url.searchParams.has('simulation')) return
  if (requete.mode === 'navigate') evenement.respondWith(page(requete, url))
  else if (FICHIERS.includes(url.pathname)) evenement.respondWith(fichier(requete))
})

async function page(requete, url) {
  const garde = await caches.match(HORS_LIGNE, { ignoreVary: true })
  try {
    const reseau = fetch(requete)
    if (!garde) return await reseau
    const reponse = await Promise.race([reseau, new Promise(resolve => setTimeout(resolve, DELAI_RESEAU, null))])
    if (reponse) return reponse
    reseau.catch(() => {}) // trop lent : la réponse tardive ne sert plus
  } catch {
    if (!garde) return Response.error()
  }
  return url.pathname === HORS_LIGNE ? garde : Response.redirect(HORS_LIGNE, 302)
}

async function fichier(requete) {
  return await caches.match(requete, { ignoreVary: true }) ?? fetch(requete)
}
