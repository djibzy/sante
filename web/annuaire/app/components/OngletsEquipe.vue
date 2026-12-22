<script setup lang="ts">
const { estGestionnaire } = useEquipe()
</script>

<template>
  <nav class="onglets" aria-label="Écrans de l'équipe">
    <NuxtLink to="/equipe">À vérifier</NuxtLink>
    <NuxtLink to="/equipe/centres">Toutes les fiches</NuxtLink>
    <NuxtLink to="/equipe/ajouter">Ajouter un centre</NuxtLink>
    <NuxtLink v-if="estGestionnaire" to="/equipe/membres">Équipe</NuxtLink>
  </nav>
</template>
