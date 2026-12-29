<script setup lang="ts">
import type { Creation } from '~/utils/outils'

// Ce que le client a dessiné dans un outil, en clair : au panier, dans le suivi et la gestion.
defineProps<{ creation?: Creation | null, ouvert?: boolean }>()
</script>

<template>
  <details v-if="creation?.resume.length" class="resume-creation" :open="ouvert">
    <summary>{{ ouvert ? 'Création du client' : 'Votre création' }}</summary>
    <ul>
      <li v-for="(ligne, i) in creation.resume" :key="i">{{ ligne }}</li>
    </ul>
  </details>
</template>

<style scoped>
.resume-creation { font-size: 0.9rem; color: var(--texte-doux); }
.resume-creation summary { cursor: pointer; padding: 4px 0; color: var(--primaire); font-weight: 650; }
.resume-creation ul { margin: 4px 0 0; padding-left: 1.1em; white-space: normal; overflow-wrap: anywhere; }
</style>
