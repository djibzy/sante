<script setup lang="ts">
/** Une règle utile mais longue : repliée sous une petite ligne, pour que l'écran respire. */
withDefaults(defineProps<{ titre?: string }>(), { titre: 'En savoir plus' })
</script>

<template>
  <details class="savoir">
    <summary>{{ titre }}</summary>
    <p><slot /></p>
  </details>
</template>

<style scoped>
.savoir { margin: 0 0 10px; color: var(--texte-doux); font-size: 0.82rem; }
.savoir summary { width: fit-content; padding: 4px 0; color: var(--primaire-fonce); font-weight: 600; cursor: pointer; }
.savoir p { margin: 2px 0 0; line-height: 1.45; }
</style>
