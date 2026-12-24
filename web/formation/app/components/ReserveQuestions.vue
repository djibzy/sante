<script setup lang="ts">
import type { QuestionReserve } from '~/types/formation'

// La réserve : toutes les questions déjà relues, à reprendre dans une nouvelle série.
defineProps<{ themes: string[], complet: boolean }>()
const emit = defineEmits<{ prendre: [question: QuestionReserve] }>()
const { appeler } = useApiFormation()
const recherche = ref('')
const trouvees = ref<QuestionReserve[] | null>(null)
const prises = ref<string[]>([])
const erreur = ref('')
const envoi = ref(false)

async function chercher() {
  erreur.value = ''
  envoi.value = true
  try {
    trouvees.value = await appeler<QuestionReserve[]>('/api/v1/equipe/questions', { query: { recherche: recherche.value } })
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
function prendre(q: QuestionReserve) {
  prises.value = [...prises.value, q.id]
  emit('prendre', q)
}
</script>

<template>
  <details class="carte bloc">
    <summary>Reprendre des questions déjà relues</summary>
    <!-- Dans le formulaire de la série : ni second formulaire, ni envoi par la touche Entrée. -->
    <div class="recherche">
      <div class="champ">
        <label for="reserve">Chercher un thème ou un mot</label>
        <input id="reserve" v-model="recherche" list="reserve-themes" maxlength="200" @keydown.enter.prevent="chercher">
        <datalist id="reserve-themes"><option v-for="t in themes" :key="t" :value="t" /></datalist>
      </div>
      <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="chercher">Chercher</button>
    </div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="trouvees" class="aide" role="status">{{ trouvees.length ? `${compter(trouvees.length, 'question')}.` : 'Aucune question relue ne correspond.' }}</p>
    <ul v-if="trouvees?.length">
      <li v-for="q in trouvees" :key="q.id">
        <LectureQuestion :question="q" />
        <p class="aide">{{ q.serie }}, {{ nomPromotion(q.promotion) }}<template v-if="q.reussite !== null"> · {{ q.reussite }} % de réussite sur {{ compter(q.reponses, 'réponse') }}</template></p>
        <button type="button" class="bouton bouton-secondaire" :disabled="complet || prises.includes(q.id)" :aria-label="`${prises.includes(q.id) ? 'Ajoutée' : 'Reprendre'} : ${q.enonce}`" @click="prendre(q)">{{ prises.includes(q.id) ? 'Ajoutée' : 'Reprendre' }}</button>
      </li>
    </ul>
  </details>
</template>

<style scoped>
summary { cursor: pointer; font-weight: 650; }
.recherche { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: end; margin: 12px 0; }
.recherche .champ { flex: 1 1 220px; margin: 0; }
ul { list-style: none; margin: 0; padding: 0; max-height: 520px; overflow-y: auto; }
li { padding: 12px 0; border-top: 1px solid var(--bordure); }
</style>
