<script setup lang="ts">
import type { QuestionSaisie } from '~/types/formation'

// L'exercice d'un staff : de 3 à 5 questions, une seule bonne réponse chacune, car on y répond
// d'un bouton dans Telegram.
const questions = defineModel<QuestionSaisie[]>({ required: true })

// Les questions dépliées, à la main ou parce qu'elles viennent d'être ajoutées : le pli ne suit pas
// ce qui s'écrit, sinon la question se fermerait à la première lettre.
const ouvertes = ref(new Set([0]))
function deplier(n: number, evenement: Event) {
  if ((evenement.target as HTMLDetailsElement).open) ouvertes.value.add(n)
  else ouvertes.value.delete(n)
}
function ajouter() {
  const premiere = questions.value.length
  ouvertes.value.add(premiere)
  questions.value = [...questions.value, ...Array.from({ length: questions.value.length ? 1 : 3 }, questionVierge)]
}
</script>

<template>
  <fieldset>
    <legend>L'exercice : 3 à 5 questions</legend>
    <p class="aide">Un professionnel de santé les relit avant la séance. N'y mettez jamais le cas d'un vrai patient.</p>
    <details v-for="(_, n) in questions" :key="n" :open="ouvertes.has(n)" @toggle="deplier(n, $event)">
      <summary>Question {{ n + 1 }}<template v-if="questions[n]!.enonce"> : {{ questions[n]!.enonce }}</template></summary>
      <ChampsQuestion v-model="questions[n]!" :n="n" unique />
      <button v-if="questions.length > 3" type="button" class="bouton bouton-discret danger" @click="questions = questions.filter((__, i) => i !== n)">Enlever la question {{ n + 1 }}</button>
    </details>
    <button v-if="questions.length < 5" type="button" class="bouton bouton-secondaire" @click="ajouter">{{ questions.length ? 'Ajouter une question' : 'Écrire les questions' }}</button>
  </fieldset>
</template>

<style scoped>
fieldset { min-width: 0; margin: 0 0 16px; padding: 0; border: 0; }
legend { font-weight: 650; margin-bottom: 4px; }
details { margin-bottom: 12px; padding: 10px 14px; border: 1.5px solid var(--bordure); border-radius: 12px; }
summary { cursor: pointer; font-weight: 650; overflow-wrap: anywhere; }
details[open] summary { margin-bottom: 10px; }
</style>
