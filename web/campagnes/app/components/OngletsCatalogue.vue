<script setup lang="ts">
// Les catalogues, côte à côte : une campagne a ses missions, ses événements, puis son rapport.
const route = useRoute()
const LIENS = [{ nom: 'Campagnes', lien: '/decouvrir' }, { nom: 'Missions', lien: '/missions' }, { nom: 'Événements', lien: '/evenements' }, { nom: 'Rapports', lien: '/rapports' }]
</script>

<template>
  <nav class="catalogues" aria-label="Catalogues">
    <NuxtLink v-for="l in LIENS" :key="l.lien" :to="l.lien" :class="{ actif: route.path === l.lien }" :aria-current="route.path === l.lien ? 'page' : undefined">{{ l.nom }}</NuxtLink>
  </nav>
</template>

<style scoped>
.catalogues { display: flex; gap: 22px; margin: 6px 0 14px; overflow-x: auto; scrollbar-width: none; border-bottom: 1px solid var(--bordure); }
.catalogues a { display: inline-flex; flex: none; align-items: center; min-height: 46px; border-bottom: 3px solid transparent; color: var(--texte-doux); font-weight: 650; text-decoration: none; }
.catalogues a:focus-visible { outline-offset: -3px; }
.catalogues .actif { border-color: var(--primaire); color: var(--primaire-fonce); }
@media (max-width: 480px) { .catalogues { gap: 14px; font-size: 0.92rem; } }
</style>
