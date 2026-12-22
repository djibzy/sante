<script setup lang="ts">
const { position, erreur, recherche, demander } = usePosition()
</script>

<template>
  <div class="autour">
    <span v-if="position" class="lieu"><Picto nom="lieu" /> Distances depuis votre position</span>
    <button v-else type="button" class="lieu" :disabled="recherche" @click="demander">
      <Picto nom="lieu" /> {{ recherche ? 'Recherche de votre position…' : 'Voir ce qui est près de moi' }}
    </button>
    <p v-if="erreur" class="aide" role="alert">{{ erreur }}</p>
  </div>
</template>

<style scoped>
.lieu { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; border: 0; background: none; padding: 0; font: inherit; font-weight: 600; color: var(--texte); }
button.lieu { cursor: pointer; text-decoration: underline; text-underline-offset: 4px; text-decoration-color: var(--contour); }
.aide { margin: 0; }
</style>
