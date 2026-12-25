<script setup lang="ts">
import type { QuestionEquipe, QuestionSaisie } from '~/types/formation'

// Une question telle que l'équipe la relit : bonnes réponses et explication comprises.
const props = defineProps<{ question: QuestionSaisie & Partial<QuestionEquipe> }>()
const contexte = computed(() => ({
  cas: props.question.cas ?? '', image_id: props.question.image_id ?? null, image_description: props.question.image_description ?? '',
}))
</script>

<template>
  <div>
    <span v-if="question.theme" class="aide">{{ question.theme }}</span>
    <ContexteQuestion :question="contexte" />
    <strong>{{ question.enonce }}</strong>
    <ul><li v-for="(c, n) in question.choix" :key="n">{{ c }} <strong v-if="question.bonnes.includes(n)" class="juste">Bonne réponse</strong></li></ul>
    <p v-if="question.explication" class="aide">{{ question.explication }}</p>
    <MediaFormation v-if="question.audio_id" :id="question.audio_id" genre="son" texte="Écouter l'explication en français" />
    <MediaFormation v-if="question.audio_bambara_id" :id="question.audio_bambara_id" genre="son" texte="Écouter l'explication en bambara" />
    <p v-if="question.retiree_le" class="alerte alerte-info">Retirée le {{ formaterDate(question.retiree_le) }} : {{ question.motif_retrait }}</p>
    <p v-else-if="question.remarque" class="alerte alerte-erreur">À corriger : {{ question.remarque }}</p>
  </div>
</template>

<style scoped>
ul { margin: 4px 0; padding-left: 1.1em; }
.juste { color: var(--succes); font-size: 0.85rem; }
</style>
