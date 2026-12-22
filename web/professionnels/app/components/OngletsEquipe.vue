<script setup lang="ts">
const { estGestionnaire, estModerateur } = useEquipe()
const onglets = computed(() => [
  ...(estModerateur.value ? [{ vers: '/equipe', nom: 'Diplômes' }, { vers: '/equipe/canal', nom: 'Canal' }] : []),
  ...(estGestionnaire.value
    ? [
        { vers: '/equipe/annonces', nom: 'Annonces' },
        { vers: '/equipe/membres', nom: 'Équipe' },
        { vers: '/equipe/journal', nom: 'Journal' },
        { vers: '/equipe/reglages', nom: 'Réglages' },
      ]
    : []),
])
</script>

<template>
  <nav class="onglets" aria-label="Écrans de l'équipe">
    <NuxtLink v-for="o in onglets" :key="o.vers" :to="o.vers">{{ o.nom }}</NuxtLink>
  </nav>
</template>
