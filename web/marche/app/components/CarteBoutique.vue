<script setup lang="ts">
import type { Boutique } from '~/types/marche'

defineProps<{ boutique: Boutique }>()
const { resume } = usePosition()
</script>

<template>
  <NuxtLink :to="`/boutiques/${boutique.slug}`" class="carte boutique">
    <PhotoProduit :photo="boutique.photo" class="facade" />
    <span class="texte">
      <strong>{{ boutique.nom }}</strong>
      <span class="aide">{{ resume(boutique) }}</span>
      <BoutiqueVerifiee v-if="boutique.est_verifiee" />
    </span>
  </NuxtLink>
</template>

<style scoped>
.boutique { display: block; text-decoration: none; color: var(--texte); }
.facade { aspect-ratio: 16 / 7; }
.texte { display: grid; gap: 3px; padding: 14px; justify-items: start; }
.texte strong { font-size: 1.08rem; }
</style>
