<script setup lang="ts">
// Prendre ou choisir une photo ; elle est réduite sur le téléphone avant l'envoi (reduireImage).
defineProps<{ envoi?: boolean }>()
const emit = defineEmits<{ choisie: [fichier: File] }>()
const champ = ref<HTMLInputElement | null>(null)
function prendre() {
  const fichier = champ.value?.files?.[0]
  if (fichier) emit('choisie', fichier)
  if (champ.value) champ.value.value = '' // la même photo peut être reprise
}
</script>

<template>
  <label class="bouton bouton-secondaire" :class="{ occupe: envoi }">
    <Picto nom="photo" /> <slot />
    <input ref="champ" type="file" accept="image/*" class="visuellement-cache" :disabled="envoi" @change="prendre">
  </label>
</template>

<style scoped>
.bouton { position: relative; }
.bouton:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
.occupe { opacity: 0.6; }
</style>
