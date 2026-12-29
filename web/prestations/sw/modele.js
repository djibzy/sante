/*
 * La tournée sans réseau (service worker). Écrit à la construction (nuxt.config.ts) : la liste des
 * fichiers de l'application et la version remplacent les deux marqueurs ci-dessous. Installé
 * seulement chez l'équipe, à l'ouverture de son espace.
 *
 * - Fichiers de l'application : gardés dès l'installation.
 * - Page de la tournée : réseau d'abord (4 secondes), sinon la copie. Elle ne contient aucune
 *   donnée : celles-ci viennent de l'API, une fois la session vérifiée.
 * - Autres écrans de l'équipe sans réseau : retour à la tournée.
 * - Jamais gardé ici : les réponses de l'API, les pages ouvertes par un lien secret.
 */
const COQUILLE = 'prestations-__VERSION__'
const FICHIERS = __FICHIERS__
const GARDES = new Set(FICHIERS)
const TOURNEE = '/equipe/tournee'
const DELAI_RESEAU = 4000

self.addEventListener('install', (evenement) => {
  evenement.waitUntil((async () => {
    const cache = await caches.open(COQUILLE)
    await cache.addAll([TOURNEE, ...FICHIERS])
    await self.skipWaiting()
  })())
})

self.addEventListener('activate', (evenement) => {
  evenement.waitUntil((async () => {
    for (const nom of await caches.keys()) {
      if (nom.startsWith('prestations-') && nom !== COQUILLE) await caches.delete(nom)
    }
    await self.clients.claim()
  })())
})

self.addEventListener('fetch', (evenement) => {
  const requete = evenement.request
  const url = new URL(requete.url)
  if (requete.method !== 'GET' || url.origin !== self.location.origin || url.searchParams.has('simulation')) return
  if (requete.mode === 'navigate') {
    if (/^\/equipe(\/|$)/.test(url.pathname)) evenement.respondWith(ecran(requete, url))
  } else if (GARDES.has(url.pathname)) {
    evenement.respondWith(fichier(requete, url))
  }
})

async function ecran(requete, url) {
  const reseau = fetch(requete)
  const garde = url.pathname === TOURNEE ? await caches.match(TOURNEE, { ignoreVary: true }) : null
  if (!garde) return reseau.catch(() => Response.redirect(TOURNEE, 302))
  reseau.catch(() => {}) // la copie a pu répondre avant lui
  const tard = new Promise(resolve => setTimeout(resolve, DELAI_RESEAU, garde))
  return Promise.race([reseau, tard]).catch(() => garde)
}

async function fichier(requete, url) {
  return (await caches.match(url.pathname, { ignoreVary: true })) ?? fetch(requete)
}
