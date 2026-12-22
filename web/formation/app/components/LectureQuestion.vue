<script setup lang="ts">
import type { QuestionSaisie } from '~/types/formation'

// Une question telle que l'équipe la relit : bonnes réponses et explication comprises.
defineProps<{ question: QuestionSaisie }>()
</script>

<template>
  <div>
    <strong>{{ question.enonce }}</strong>
    <ul><li v-for="(c, n) in question.choix" :key="n">{{ c }} <strong v-if="question.bonnes.includes(n)" class="juste">Bonne réponse</strong></li></ul>
    <p v-if="question.explication" class="aide">{{ question.explication }}</p>
  </div>
</template>

<style scoped>
ul { margin: 4px 0; padding-left: 1.1em; }
.juste { color: var(--succes); font-size: 0.85rem; }
</style>
