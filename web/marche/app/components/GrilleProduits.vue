<script setup lang="ts">
import type { Produit } from '~/types/marche'

defineProps<{ produits: Produit[], rayon?: boolean }>()
</script>

<template>
  <ul class="liste-nue grille">
    <li v-for="p in produits" :key="p.id"><CarteProduit :produit="p" :rayon="rayon" /></li>
  </ul>
</template>

<style scoped>
.grille { display: grid; gap: 12px; grid-template-columns: repeat(2, minmax(0, 1fr)); }
.grille li { display: grid; min-width: 0; }
@media (min-width: 640px) { .grille { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; } }
@media (min-width: 960px) { .grille { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
</style>
