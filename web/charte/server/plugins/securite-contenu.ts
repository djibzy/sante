import { randomBytes } from 'node:crypto'

/**
 * Politique de sécurité du contenu (CSP) des pages de chaque interface. Seuls s'exécutent les
 * scripts du site et ses scripts en ligne, marqués d'un nonce tiré à chaque réponse : un texte
 * injecté dans une page (nom de produit, avis…) ne pourrait pas lancer de script. Les appels ne
 * vont qu'aux services déclarés dans la configuration publique (clés « api… » : l'API du produit
 * et le service Comptes) ; aucune page ne peut être affichée dans le cadre d'un autre site, sauf
 * ceux du réglage serveur `cadresParents` (Bibou, Formation, marché : Telegram, pour leur mini-app).
 */
const origine = (adresse: string) => {
  try {
    return new URL(adresse).origin
  } catch {
    return '' // adresse relative : même origine que le site
  }
}

export default defineNitroPlugin((nitro) => {
  nitro.hooks.hook('render:html', (html, { event }) => {
    const nonce = randomBytes(16).toString('base64')
    const marquer = (morceaux: string[]) =>
      morceaux.map(m => m.replace(/<script\b(?![^>]*\bnonce=)/g, `<script nonce="${nonce}"`))
    html.head = marquer(html.head)
    html.bodyPrepend = marquer(html.bodyPrepend)
    html.body = marquer(html.body)
    html.bodyAppend = marquer(html.bodyAppend)

    const config = useRuntimeConfig(event) as Record<string, unknown>
    const publique = config.public as Record<string, unknown>
    // Sites autorisés à afficher l'interface dans un cadre (Bibou, Formation, marché : Telegram sur le web,
    // pour leur mini-app) ; par défaut, aucun.
    const parents = String(config.cadresParents ?? '').split(/\s+/).filter(o => /^https:\/\/[a-z0-9.-]+$/.test(o))
    const services = Object.keys(publique)
      .filter(cle => /^api[A-Z]/.test(cle))
      .map(cle => origine(String(publique[cle])))
      .filter(Boolean)
      .join(' ')
    const chiffre = services.split(' ').every(o => !o || o.startsWith('https:'))
    setResponseHeader(event, 'Content-Security-Policy', [
      "default-src 'self'",
      `script-src 'self' 'nonce-${nonce}'`,
      "style-src 'self' 'unsafe-inline'", // attributs style des composants
      `img-src 'self' data: blob: https: ${services}`,
      // Les vidéos se lisent depuis un blob : le lecteur reçoit le fichier par l'API (jamais
      // d'adresse publique), et le navigateur mesure une vidéo choisie avant de l'envoyer.
      "media-src 'self' blob:",
      "font-src 'self' data:",
      `connect-src 'self' ${services}`,
      "worker-src 'self'",
      "manifest-src 'self'",
      "object-src 'none'",
      "base-uri 'self'",
      "form-action 'self'",
      `frame-ancestors ${parents.length ? parents.join(' ') : "'none'"}`,
      ...(chiffre ? ['upgrade-insecure-requests'] : []),
    ].join('; '))
  })
})
