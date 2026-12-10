<script setup lang="ts">
import type { ConseilResume } from '~/types/conseils'

defineProps<{ conseils: ConseilResume[] }>()
const adresse = useAdresseImage()
</script>

<template>
  <ul class="cartes-conseils">
    <li v-for="c in conseils" :key="c.slug" class="carte conseil">
      <img v-if="c.image" :src="adresse(c.image)" alt="" width="400" height="225" loading="lazy">
      <div class="contenu">
        <h3><NuxtLink :to="`/conseils/${c.slug}`">{{ c.titre }}</NuxtLink></h3>
        <p>{{ c.resume }}</p>
      </div>
    </li>
  </ul>
</template>

<style scoped>
.cartes-conseils { list-style: none; margin: 0; padding: 0; display: grid; gap: 16px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 260px), 1fr)); }
.conseil { position: relative; overflow: hidden; display: grid; align-content: start; }
.conseil img { width: 100%; height: auto; aspect-ratio: 16 / 9; object-fit: cover; background: var(--fond-doux); }
.contenu { padding: 14px 16px 16px; }
.conseil h3 { margin: 0 0 6px; font-size: 1.1rem; }
.conseil h3 a { color: var(--texte); text-decoration: none; }
.conseil h3 a::after { content: ''; position: absolute; inset: 0; }
.conseil h3 a:hover { color: var(--primaire); text-decoration: underline; }
.conseil p { margin: 0; color: var(--texte-doux); }
</style>
