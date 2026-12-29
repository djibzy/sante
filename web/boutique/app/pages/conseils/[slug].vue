<script setup lang="ts">
import type { ConseilDetail } from '~/types/conseils'

const route = useRoute()
const config = useRuntimeConfig()
const adresse = useAdresseImage()
const { data: conseil, error } = await useBoutiqueFetch<ConseilDetail>(() => `/api/v1/conseils/${route.params.slug}`)
if (!conseil.value) {
  throw createError({ statusCode: error.value?.statusCode === 503 ? 503 : 404, statusMessage: 'Conseil introuvable', fatal: true })
}
const origine = useRequestURL().origin
useSeoMeta({
  title: () => conseil.value?.titre ?? 'Conseil',
  description: () => conseil.value?.resume,
  ogType: 'article',
  ogImage: () => (conseil.value?.image ? new URL(adresse(conseil.value.image), origine).href : undefined),
})
useHead(() => ({
  script: conseil.value
    ? [{
        type: 'application/ld+json',
        innerHTML: JSON.stringify({
          '@context': 'https://schema.org',
          '@type': 'Article',
          headline: conseil.value.titre,
          description: conseil.value.resume,
          datePublished: conseil.value.publie_le,
          dateModified: conseil.value.modifie_le,
          publisher: { '@type': 'Organization', name: String(config.public.nomMarque || 'Bibou') },
        }),
      }]
    : [],
}))
</script>

<template>
  <article v-if="conseil" class="conteneur un-conseil">
    <nav class="fil" aria-label="Fil d'Ariane"><NuxtLink to="/conseils">Conseils</NuxtLink></nav>
    <h1>{{ conseil.titre }}</h1>
    <p class="chapeau">{{ conseil.resume }}</p>
    <p v-if="conseil.publie_le" class="aide">Publié le {{ formaterDate(conseil.publie_le) }}</p>
    <img v-if="conseil.image" :src="adresse(conseil.image)" alt="" class="illustration" width="800" height="450">
    <TexteConseil :corps="conseil.corps" />
    <p><ChartePartager :titre="conseil.titre" :detail="conseil.resume" :photo="conseil.image ? adresse(conseil.image) : null" libelle="Partager ce conseil" /></p>
    <div class="carte suite">
      <p><strong>Une question ?</strong> Écrivez-nous, une personne de l'équipe vous répond.</p>
      <NuxtLink to="/contact" class="bouton bouton-secondaire">Nous contacter</NuxtLink>
    </div>
  </article>
</template>

<style scoped>
.un-conseil { padding-top: 20px; max-width: 780px; }
.fil { margin-bottom: 8px; font-size: 0.95rem; }
.un-conseil h1 { margin: 0 0 8px; }
.chapeau { font-size: 1.1rem; color: var(--texte-doux); margin: 0 0 6px; }
.illustration { width: 100%; height: auto; border-radius: var(--rayon); margin: 12px 0 8px; }
.suite { margin-top: 24px; padding: 18px; display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; }
.suite p { margin: 0; }
</style>
