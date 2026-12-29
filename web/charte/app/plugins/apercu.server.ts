/**
 * L'aperçu d'un lien partagé (WhatsApp, Facebook, Telegram) : à défaut de mieux, l'image du site.
 * WhatsApp veut une adresse complète et moins de 600 Ko. Une page qui a sa photo ou son titre les
 * donne avec useSeoMeta. L'adresse annoncée ne porte jamais ce qui suit « ? ».
 */
export default defineNuxtPlugin(() => {
  const { origin, pathname } = useRequestURL()
  useSeoMeta({ ogType: 'website', ogUrl: `${origin}${pathname}`, ogImage: `${origin}/apercu.jpg`, twitterCard: 'summary_large_image' })
})
