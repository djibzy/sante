<script setup lang="ts">
// Les choix d'une question, à cocher : un seul, ou plusieurs quand plusieurs sont bons.
defineProps<{ question: { id: string, choix: string[], plusieurs: boolean }, coches: number[] }>()
defineEmits<{ cocher: [rang: number] }>()
</script>

<template>
  <div class="options">
    <label v-for="(texte, i) in question.choix" :key="`${question.id}-${i}`" class="reponse" :class="{ cochee: coches.includes(i) }">
      <input :type="question.plusieurs ? 'checkbox' : 'radio'" :name="`choix-${question.id}`" :checked="coches.includes(i)" @change="$emit('cocher', i)">
      <span>{{ texte }}</span>
    </label>
  </div>
</template>

<style scoped>
.options { display: grid; gap: 8px; }
.reponse { display: flex; gap: 12px; align-items: center; min-height: 52px; padding: 10px 14px; border: 1.5px solid var(--bordure); border-radius: 12px; cursor: pointer; }
.reponse input { width: 22px; height: 22px; flex-shrink: 0; margin: 0; accent-color: var(--primaire); }
.reponse.cochee { border-color: var(--primaire); background: var(--primaire-clair); }
.reponse:has(:focus-visible) { outline: 3px solid var(--accent); outline-offset: 2px; }
</style>
