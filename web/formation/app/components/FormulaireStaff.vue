<script setup lang="ts">
import type { GenreStaff, QuestionSaisie, StaffExposant } from '~/types/formation'

// Proposer un sujet, ou corriger celui que l'équipe a renvoyé.
const props = defineProps<{ promotion: string, staff: StaffExposant | null }>()
const emit = defineEmits<{ enregistre: [], fermer: [] }>()
const { appeler } = useApiFormation()
const s = props.staff
const fiche = reactive({
  genre: (s?.genre ?? 'expose') as GenreStaff,
  sujet: s?.sujet ?? '',
  plan: s?.plan.length ? [...s.plan] : ['', '', ''],
  motivation: s?.motivation ?? '',
  disponibilites: s?.disponibilites ?? '',
  avec: '',
})
const questions = ref<QuestionSaisie[]>(s?.questions.length ? s.questions.map(q => ({ ...q, choix: [...q.choix], bonnes: [...q.bonnes] })) : [])
const erreur = ref('')
const envoi = ref(false)

async function envoyer() {
  const exercice = exerciceStaff(fiche.genre === 'exercice' ? questions.value : [])
  erreur.value = exercice.probleme || (fiche.genre === 'exercice' && !exercice.questions.length ? 'Écrivez les questions de votre exercice.' : '')
  if (erreur.value) return
  envoi.value = true
  try {
    const body = {
      ...fiche, plan: fiche.genre === 'expose' ? fiche.plan : [], questions: exercice.questions,
      avec: fiche.avec.split(/[\s,;]+/).filter(Boolean),
    }
    if (s) await appeler(`/api/v1/staffs/${s.id}`, { method: 'PUT', body })
    else await appeler(`/api/v1/promotions/${props.promotion}/staffs`, { method: 'POST', body })
    emit('enregistre')
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <form class="carte bloc" @submit.prevent="envoyer">
    <h2>{{ s ? 'Corriger mon sujet' : 'Proposer un sujet' }}</h2>
    <fieldset v-if="!s" class="genres">
      <legend>Que proposez-vous ?</legend>
      <label class="case"><input v-model="fiche.genre" type="radio" value="expose"> <span><strong>Un exposé</strong><br><span class="aide">5 minutes pour présenter, puis les questions du groupe.</span></span></label>
      <label class="case"><input v-model="fiche.genre" type="radio" value="exercice"> <span><strong>Un exercice</strong><br><span class="aide">Des questions sur un point difficile. Vous animez la correction.</span></span></label>
    </fieldset>
    <div class="champ"><label for="sujet">Sujet</label><input id="sujet" v-model="fiche.sujet" required minlength="5" maxlength="160"></div>
    <fieldset v-if="fiche.genre === 'expose'">
      <legend>Votre plan en trois points</legend>
      <div v-for="n in 3" :key="n" class="champ"><input v-model="fiche.plan[n - 1]" required minlength="3" maxlength="200" :aria-label="`Point ${n} du plan`" :placeholder="`Point ${n}`"></div>
    </fieldset>
    <div class="champ">
      <label for="motivation">Pourquoi ce sujet ?{{ fiche.genre === 'expose' ? ' (facultatif)' : '' }}</label>
      <textarea id="motivation" v-model="fiche.motivation" rows="2" maxlength="600" :required="fiche.genre === 'exercice'" :minlength="fiche.genre === 'exercice' ? 10 : 0" />
      <span class="aide">Le groupe le lira. Par exemple, un point qui vous a posé problème.</span>
    </div>
    <QuestionsStaff v-if="fiche.genre === 'exercice'" v-model="questions" />
    <div class="champ"><label for="disponibilites">Vos jours et heures possibles</label><input id="disponibilites" v-model="fiche.disponibilites" required minlength="3" maxlength="300" placeholder="Mardi et jeudi après 20 h"></div>
    <div class="champ">
      <label for="avec">Avec des camarades ? (facultatif)</label>
      <input id="avec" v-model="fiche.avec" maxlength="60" placeholder="YS-26-0012">
      <span class="aide">Leur matricule, deux au plus. Ils doivent être dans ce groupe.{{ s && s.exposants.length > 1 ? ' Laissez vide pour garder les mêmes.' : '' }}</span>
    </div>
    <p class="alerte alerte-info">Si votre sujet est retenu, votre nom, votre école et votre filière seront annoncés dans le groupe et dans la communauté Telegram.</p>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div class="boutons">
      <button type="submit" class="bouton" :disabled="envoi">Envoyer à l'équipe</button>
      <button type="button" class="bouton bouton-discret" @click="emit('fermer')">Annuler</button>
    </div>
  </form>
</template>

<style scoped>
fieldset { min-width: 0; margin: 0 0 8px; padding: 0; border: 0; }
legend { font-weight: 650; margin-bottom: 8px; }
.genres .case { margin: 0 0 10px; }
</style>
