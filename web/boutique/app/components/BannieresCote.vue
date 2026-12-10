<script setup lang="ts">
// Bannières verticales : de part et d'autre de la page sur un grand écran, où il reste de la
// place ; ailleurs, à la suite du contenu, avant le pied de page. Deux au plus.
const { bannieresCote } = await useVitrine()
const adresse = useAdresseImage()
</script>

<template>
  <aside v-if="bannieresCote.length" class="bannieres-cote" aria-label="À découvrir chez Yasal Santé">
    <NuxtLink
      v-for="(b, i) in bannieresCote" :key="b.id" :to="b.lien"
      :target="estExterne(b.lien) ? '_blank' : undefined"
      class="verticale" :class="i === 0 ? 'gauche' : 'droite'"
    >
      <picture>
        <source :srcset="adresse(b.image_fixe)" media="(prefers-reduced-motion: reduce)">
        <img :src="adresse(b.image)" :alt="b.titre" width="320" height="1200" loading="lazy">
      </picture>
    </NuxtLink>
  </aside>
</template>

<style scoped>
.bannieres-cote { display: flex; justify-content: center; flex-wrap: wrap; gap: 16px; margin: 2.5rem auto 0; padding: 0 16px; }
.verticale { display: block; width: min(42%, 160px); border-radius: 10px; overflow: hidden; background: var(--fond-doux); }
/* 320 × 1200 : le format des bannières verticales. */
.verticale img { display: block; width: 100%; height: auto; aspect-ratio: 4 / 15; object-fit: cover; }
/* Grand écran : les bannières se rangent dans les marges, à hauteur de lecture. */
@media (min-width: 1460px) {
  .bannieres-cote { margin: 0; padding: 0; }
  .verticale { position: fixed; top: 170px; width: 150px; z-index: 5; }
  .verticale.gauche { left: calc((100vw - 1120px) / 4 - 75px); }
  .verticale.droite { right: calc((100vw - 1120px) / 4 - 75px); }
}
</style>
