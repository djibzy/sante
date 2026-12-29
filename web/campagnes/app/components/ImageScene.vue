<script setup lang="ts">
// Une image dessinée (utils/scenes.ts) : décor, jamais une information. La couleur vient de la
// campagne quand on la connaît, sinon de celle qui l'entoure (`--campagne`).
const props = defineProps<{ scene: Scene; couleur?: string | null }>()
const style = computed(() => props.couleur ? { '--campagne': props.couleur } : undefined)
</script>

<template>
  <!-- eslint-disable-next-line vue/no-v-html -->
  <svg class="image-scene" viewBox="0 0 400 220" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true" :style="style" v-html="dessin(scene)" />
</template>

<style scoped>
.image-scene { display: block; width: 100%; max-width: none; aspect-ratio: 400 / 220; }
</style>
