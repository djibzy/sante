<script setup lang="ts">
import type { Orateur } from '~/types/formation'

// À plusieurs, chacun peut avoir sa note. Sans elle, la note de l'exposé vaut pour lui.
defineProps<{ uid: string }>()
const orateurs = defineModel<Orateur[]>({ required: true })
</script>

<template>
  <details v-if="orateurs.length > 1" :open="orateurs.some(o => o.note !== null || o.appreciation)">
    <summary>Donner une note à part à chacun</summary>
    <p class="aide">Laissez vide pour garder la note de l'exposé.</p>
    <div v-for="o in orateurs" :key="o.inscription_id" class="grille-champs">
      <div class="champ"><label :for="`note-${uid}-${o.inscription_id}`">Note de {{ o.nom }}, sur 20</label><input :id="`note-${uid}-${o.inscription_id}`" v-model.number="o.note" type="number" min="0" max="20" step="1"></div>
      <div class="champ"><label :for="`avis-${uid}-${o.inscription_id}`">Avis pour {{ o.nom }}</label><input :id="`avis-${uid}-${o.inscription_id}`" v-model="o.appreciation" maxlength="1000"></div>
    </div>
  </details>
</template>

<style scoped>
details { margin-bottom: 14px; }
summary { cursor: pointer; font-weight: 650; padding: 8px 0; }
</style>
