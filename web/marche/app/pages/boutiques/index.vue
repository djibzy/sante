<script setup lang="ts">
import type { Boutique } from '~/types/marche'

useSeoMeta({ title: 'Les boutiques' })
const { data: boutiques, error } = await useMarcheFetch<Boutique[]>('/api/v1/boutiques')
const { parDistance } = usePosition()
const triees = computed(() => parDistance(boutiques.value ?? [], b => b))
</script>

<template>
  <div>
    <h1>Les boutiques</h1>
    <AutourDeMoi class="autour" />
    <p v-if="error" class="alerte alerte-erreur" role="alert">{{ messageErreur(error) }}</p>
    <ul v-else-if="triees.length" class="liste-nue boutiques">
      <li v-for="b in triees" :key="b.id"><CarteBoutique :boutique="b" /></li>
    </ul>
    <p v-else class="carte vide">Aucune boutique ouverte pour le moment.</p>
  </div>
</template>

<style scoped>
.autour { margin-bottom: 14px; }
.boutiques { display: grid; gap: 14px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 260px), 1fr)); }
</style>
