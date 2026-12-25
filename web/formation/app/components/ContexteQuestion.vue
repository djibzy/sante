<script setup lang="ts">
import type { ContexteQuestion } from '~/types/formation'

// Ce qui se lit avant la question : le cas pratique et l'image. « image » : celle déjà sur le
// téléphone, pour un exercice fait sans réseau.
defineProps<{ question: ContexteQuestion, image?: string, sansCas?: boolean }>()
</script>

<template>
  <div>
    <div v-if="question.cas && !sansCas" class="cas"><strong>Cas pratique</strong><p>{{ question.cas }}</p></div>
    <img v-if="image" :src="image" :alt="question.image_description">
    <MediaFormation v-else-if="question.image_id" :id="question.image_id" genre="image" :texte="question.image_description" />
  </div>
</template>

<style scoped>
.cas { margin: 0 0 14px; padding: 12px 14px; border-left: 4px solid var(--or-du-mali); border-radius: 0 10px 10px 0; background: var(--fond-doux); }
.cas p { margin: 4px 0 0; white-space: pre-line; }
img { display: block; max-width: 100%; max-height: 420px; margin: 0 0 12px; border-radius: 10px; border: 1px solid var(--bordure); }
</style>
