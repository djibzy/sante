<script setup lang="ts">
// Bannières larges en haut des pages : nos propres offres (campagnes, formations, matériel),
// réglées dans la gestion (Vitrine). Deux au plus ; rien de réglé : rien n'est montré.
const { bannieresHaut } = await useVitrine()
const adresse = useAdresseImage()
</script>

<template>
  <section v-if="bannieresHaut.length" class="conteneur bannieres-haut" aria-label="À la une chez Yasal Santé">
    <NuxtLink
      v-for="b in bannieresHaut" :key="b.id" :to="b.lien"
      :target="estExterne(b.lien) ? '_blank' : undefined"
      class="banniere"
    >
      <picture>
        <source :srcset="adresse(b.image_fixe)" media="(prefers-reduced-motion: reduce)">
        <img :src="adresse(b.image)" :alt="b.titre" width="1600" height="320" loading="lazy">
      </picture>
    </NuxtLink>
  </section>
</template>

<style scoped>
.bannieres-haut { display: grid; gap: 8px; margin-top: 12px; }
.banniere { display: block; border-radius: 10px; overflow: hidden; background: var(--fond-doux); }
/* 1600 × 320 : le format des bannières, que l'image envoyée soit juste ou non. */
.banniere img { display: block; width: 100%; height: auto; aspect-ratio: 5 / 1; object-fit: cover; }
.banniere:focus-visible { outline-offset: 3px; }
</style>
