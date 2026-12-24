<script setup lang="ts">
import type { Campagne } from '~/types/campagnes'

// L'évaluation : ce que l'on retient et les suites à donner, en deux phrases, pour le rapport.
const props = defineProps<{ campagne: Campagne; reference: string }>()
const emit = defineEmits<{ enregistree: [] }>()
const { appeler } = useApiCampagnes()
const evaluation = reactive({ lecons: '', suites: '' })
watch(() => props.campagne, c => Object.assign(evaluation, { lecons: c.lecons, suites: c.suites }), { immediate: true })
const erreur = ref('')
const message = ref('')
const envoi = ref(false)

async function evaluer() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/campagnes/${props.reference}/evaluation`, {
      method: 'PUT', body: { ...evaluation, revision_attendue: props.campagne.revision },
    })
    message.value = 'Évaluation consignée : elle figure dans le rapport.'
    emit('enregistree')
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) emit('enregistree')
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <form v-if="campagne.evaluable" class="carte fiche" @submit.prevent="evaluer">
      <h2>Évaluation</h2>
      <p class="rappel">Ce que la campagne apprend, pendant qu'on s'en souvient. Deux phrases suffisent ; elles figurent dans le rapport. L'avis des bénévoles et les indicateurs sont dans le bilan.</p>
      <div class="champ large-champ">
        <label for="lecons">Ce que l'on retient</label>
        <textarea id="lecons" v-model="evaluation.lecons" rows="2" maxlength="200" placeholder="Les causeries du soir attirent davantage que celles du matin" />
      </div>
      <div class="champ large-champ">
        <label for="suites">Suites à donner</label>
        <textarea id="suites" v-model="evaluation.suites" rows="2" maxlength="200" placeholder="Refaire en mars avec deux lycées de plus" />
      </div>
      <div class="boutons"><button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Consigner l'évaluation</button></div>
    </form>
    <div v-else-if="campagne.lecons || campagne.suites" class="carte fiche">
      <h2>Évaluation</h2>
      <dl class="definitions">
        <div v-if="campagne.lecons"><dt>Ce que l'on retient</dt><dd>{{ campagne.lecons }}</dd></div>
        <div v-if="campagne.suites"><dt>Suites à donner</dt><dd>{{ campagne.suites }}</dd></div>
      </dl>
    </div>
  </div>
</template>

<style scoped>
.fiche .large-champ { max-width: 640px; }
.large-champ textarea { width: 100%; }
</style>
