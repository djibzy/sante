<script setup lang="ts">
// Pied de page commun, sur le fond foncé du produit : ce que le site dit de lui (« slot »), les
// autres outils, puis la signature, toujours tout en bas.
import type { Outil } from '../composables/useOutils'

defineProps<{ nom: string, ici: Outil }>()
</script>

<template>
  <footer class="pied">
    <div class="conteneur">
      <slot />
      <CharteOutils :ici="ici" />
      <CharteSignature :nom="nom" />
    </div>
  </footer>
</template>

<style scoped>
.pied { margin-top: 3rem; padding: 2rem 0 1rem; border-top: 1px solid var(--bordure); background: var(--fond-doux); }
.pied :slotted(p) { margin: 0 0 0.4em; color: var(--texte-doux); font-size: 0.92rem; }
</style>
