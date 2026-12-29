<script setup lang="ts">
// Lien vers un outil de création. Un lien ordinaire, pas NuxtLink : l'outil est une page à part.
defineProps<{ vers: string, titre: string, texte?: string }>()
const ouverts = useOutilsOuverts()
</script>

<template>
  <a v-if="ouverts" :href="vers" class="lien-outil">
    <strong>{{ titre }}</strong>
    <span v-if="texte">{{ texte }}</span>
  </a>
</template>

<style scoped>
.lien-outil { display: grid; gap: 2px; margin: 0 0 16px; padding: 14px 16px; border-radius: var(--rayon); background: var(--primaire-clair); color: var(--primaire-fonce); text-decoration: none; }
.lien-outil:hover { box-shadow: inset 0 0 0 2px var(--primaire); }
.lien-outil span { font-size: 0.92rem; }
</style>
