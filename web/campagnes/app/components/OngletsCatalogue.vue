<script setup lang="ts">
// Les deux catalogues, côte à côte : une campagne a plusieurs missions.
const route = useRoute()
const LIENS = [{ nom: 'Campagnes', lien: '/decouvrir' }, { nom: 'Missions', lien: '/missions' }]
</script>

<template>
  <nav class="deux" aria-label="Catalogues">
    <NuxtLink v-for="l in LIENS" :key="l.lien" :to="l.lien" :class="{ actif: route.path === l.lien }" :aria-current="route.path === l.lien ? 'page' : undefined">{{ l.nom }}</NuxtLink>
  </nav>
</template>

<style scoped>
.deux { display: flex; gap: 22px; margin: 6px 0 14px; border-bottom: 1px solid var(--bordure); }
.deux a { display: inline-flex; align-items: center; min-height: 46px; margin-bottom: -1px; border-bottom: 3px solid transparent; color: var(--texte-doux); font-weight: 650; text-decoration: none; }
.deux .actif { border-color: var(--primaire); color: var(--primaire-fonce); }
</style>
