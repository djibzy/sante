import { getCookie } from 'h3'

/**
 * Mode aperçu du propriétaire (cookie « bibou_apercu ») : la page est construite dans le
 * navigateur, qui seul connaît la session et peut demander le catalogue d'essai à l'API. Les
 * autres visiteurs gardent le rendu serveur habituel ; l'API, elle, ne montre les produits
 * d'essai qu'au propriétaire.
 */
export default defineEventHandler((event) => {
  if (getCookie(event, 'bibou_apercu') !== '1') return
  event.context.nuxt ||= {}
  event.context.nuxt.noSSR = true
})
