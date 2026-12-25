<script setup lang="ts">
import type { QuestionEquipe, Retrait, SerieEquipe } from '~/types/formation'

// Lire les questions d'une série. Le professionnel de santé valide ou dit quoi corriger, question
// par question ; une erreur vue après la publication se retire aussitôt.
const props = defineProps<{ serie: SerieEquipe, envoi: boolean }>()
const emit = defineEmits<{ agir: [action: () => Promise<string>], corriger: [brouillon: SerieEquipe] }>()
const { appeler } = useApiFormation()
const { estRelecteur, estGestionnaire } = useEquipe()
const remarques = reactive<Record<string, string>>({})
const ecrites = computed(() => Object.entries(remarques).filter(([, texte]) => texte.trim().length >= 3))
const retrait = reactive({ question: '', motif: '', corriger: true })
const aRelire = computed(() => estRelecteur.value && props.serie.statut === 'brouillon')

const relire = () => emit('agir', async () => {
  await appeler(`/api/v1/equipe/series/${props.serie.id}/relecture`, { method: 'POST' })
  return `« ${props.serie.titre} » est relue. L'équipe peut la publier.`
})
const envoyer = () => emit('agir', async () => {
  const body = { remarques: ecrites.value.map(([question_id, texte]) => ({ question_id, texte })) }
  await appeler(`/api/v1/equipe/series/${props.serie.id}/remarques`, { method: 'POST', body })
  for (const cle of Object.keys(remarques)) Reflect.deleteProperty(remarques, cle)
  return 'Vos remarques sont envoyées. L\'équipe corrige, puis vous relirez.'
})
const retirer = (q: QuestionEquipe) => emit('agir', async () => {
  const { brouillon, notes_recalculees: notes, prevenus_par_telegram: prevenus } = await appeler<Retrait>(
    `/api/v1/equipe/questions/${q.id}/retrait`, { method: 'POST', body: { motif: retrait.motif, corriger: retrait.corriger } })
  retrait.question = ''
  if (brouillon && estGestionnaire.value) emit('corriger', brouillon)
  return [
    'Question retirée : les étudiants ne la voient plus.',
    notes ? `${notes > 1 ? `${notes} notes recalculées` : 'Une note recalculée'}.` : '',
    prevenus ? `${compter(prevenus, 'étudiant')} prévenu${prevenus > 1 ? 's' : ''} par Telegram.` : '',
    brouillon ? `Pour la corriger : brouillon « ${brouillon.titre} ».` : '',
  ].filter(Boolean).join(' ')
})
</script>

<template>
  <div>
    <ol class="questions">
      <li v-for="q in serie.questions" :key="q.id">
        <LectureQuestion :question="q" />
        <template v-if="aRelire">
          <div v-if="q.id in remarques" class="champ">
            <label :for="`remarque-${q.id}`">Que faut-il corriger ?</label>
            <textarea :id="`remarque-${q.id}`" v-model="remarques[q.id]" rows="2" maxlength="500" />
          </div>
          <button v-else type="button" class="bouton bouton-discret" :aria-label="`Signaler une erreur dans « ${q.enonce} »`" @click="remarques[q.id] = ''">Signaler une erreur</button>
        </template>
        <template v-if="serie.statut === 'publiee' && !q.retiree_le">
          <form v-if="retrait.question === q.id" class="retrait" @submit.prevent="retirer(q)">
            <p>La question sort de la série tout de suite. Les notes déjà données sont refaites sans elle.</p>
            <div class="champ">
              <label :for="`retrait-${q.id}`">Quelle est l'erreur ? (les étudiants le liront)</label>
              <input :id="`retrait-${q.id}`" v-model="retrait.motif" required minlength="3" maxlength="300">
            </div>
            <label class="case"><input v-model="retrait.corriger" type="checkbox"> <span>Garder une copie à corriger<br><span class="aide">Elle attend dans un brouillon, à faire relire avant d'être publiée.</span></span></label>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">Retirer la question</button>
              <button type="button" class="bouton bouton-discret" @click="retrait.question = ''">Annuler</button>
            </div>
          </form>
          <button v-else type="button" class="bouton bouton-discret danger" :aria-label="`Retirer cette question : ${q.enonce}`" @click="Object.assign(retrait, { question: q.id, motif: '', corriger: true })">Retirer cette question</button>
        </template>
      </li>
    </ol>
    <div v-if="aRelire" class="boutons">
      <button v-if="Object.keys(remarques).length" type="button" class="bouton" :disabled="envoi || !ecrites.length" @click="envoyer">Envoyer mes remarques</button>
      <button v-else type="button" class="bouton" :disabled="envoi || !serie.questions.length" @click="relire">Valider ces questions et leurs réponses</button>
    </div>
  </div>
</template>

<style scoped>
.questions { display: grid; gap: 18px; padding-left: 1.4em; }
.questions + .boutons { margin-bottom: 12px; }
.retrait { margin-top: 10px; padding: 12px 14px; border: 1.5px solid var(--danger); border-radius: 10px; }
</style>
