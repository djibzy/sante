<script setup lang="ts">
import type { QuestionSaisie } from '~/types/formation'

// Les champs d'une question : l'énoncé, les choix avec les bonnes réponses cochées, l'explication.
const q = defineModel<QuestionSaisie>({ required: true })
defineProps<{ n: number }>()

function basculer(i: number) {
  const bonnes = q.value.bonnes
  q.value.bonnes = bonnes.includes(i) ? bonnes.filter(b => b !== i) : [...bonnes, i]
}
</script>

<template>
  <div>
    <div class="champ"><label :for="`enonce-${n}`">Question</label><textarea :id="`enonce-${n}`" v-model="q.enonce" rows="2" required minlength="5" maxlength="1000" /></div>
    <p class="aide">Écrivez les choix, puis cochez la ou les bonnes réponses.</p>
    <div v-for="(_, i) in q.choix" :key="i" class="choix">
      <input type="checkbox" :checked="q.bonnes.includes(i)" :aria-label="`Question ${n + 1}, choix ${i + 1} : bonne réponse`" @change="basculer(i)">
      <input v-model="q.choix[i]" type="text" maxlength="300" :aria-label="`Question ${n + 1}, choix ${i + 1}`" :placeholder="`Choix ${i + 1}`">
    </div>
    <button v-if="q.choix.length < 6" type="button" class="bouton bouton-discret" @click="q.choix.push('')">Ajouter un choix</button>
    <div class="champ"><label :for="`explication-${n}`">Explication montrée à la correction</label><textarea :id="`explication-${n}`" v-model="q.explication" rows="2" maxlength="1000" /></div>
  </div>
</template>

<style scoped>
.choix { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
.choix input[type='checkbox'] { width: 24px; height: 24px; flex-shrink: 0; margin: 0; accent-color: var(--primaire); }
.choix input[type='text'] { flex: 1; min-width: 0; min-height: 46px; padding: 0 0.9em; border: 1.5px solid var(--bordure); border-radius: 10px; font: inherit; color: inherit; background: var(--surface); }
</style>
