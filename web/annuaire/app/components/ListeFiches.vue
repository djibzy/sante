<script setup lang="ts">
import type { CentreEquipe } from '~/types/annuaire'

defineProps<{ fiches: CentreEquipe[], nomCommune: (code: string) => string }>()
</script>

<template>
  <ul class="liste-simple">
    <li v-for="c in fiches" :key="c.id">
      <NuxtLink :to="`/equipe/centre/${c.id}`" class="carte fiche">
        <strong>{{ c.nom }}</strong>
        <span>{{ c.quartier }}, {{ nomCommune(c.commune) }}</span>
        <span :class="{ danger: c.signalements.length }">{{ etatFiche(c) }}</span>
      </NuxtLink>
    </li>
  </ul>
</template>

<style scoped>
.fiche { display: grid; gap: 2px; padding: 14px 16px; color: var(--texte); text-decoration: none; }
.fiche:hover { border-color: var(--primaire); }
.fiche span { color: var(--texte-doux); font-size: 0.95rem; }
.fiche .danger { color: var(--danger); }
</style>
