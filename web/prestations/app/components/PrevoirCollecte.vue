<script setup lang="ts">
import type { Collecte, ContratResume } from '~/types/prestations'

// La structure appelle : une collecte en plus de son calendrier.
const props = defineProps<{ contrats: ContratResume[]; jour?: string }>()
const emit = defineEmits<{ fait: [collecte: Collecte]; fermer: [] }>()
const { appeler } = useApiPrestations()
const contratId = ref(props.contrats.length === 1 ? props.contrats[0]!.id : '')
const prevueLe = ref(props.jour && props.jour > aujourdHui() ? props.jour : aujourdHui())
const observations = ref('')
const envoi = ref(false)
const erreur = ref('')

async function valider() {
  erreur.value = ''
  envoi.value = true
  try {
    emit('fait', await appeler<Collecte>('/api/v1/collectes/ponctuelles', {
      method: 'POST',
      body: { contrat_id: contratId.value, prevue_le: prevueLe.value, observations: observations.value },
    }))
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <form class="formulaire-terrain" @submit.prevent="valider">
    <h3>Prévoir une collecte</h3>
    <div class="grille-champs">
      <div v-if="contrats.length !== 1" class="champ">
        <label for="prevoir-structure">Structure</label>
        <select id="prevoir-structure" v-model="contratId" required>
          <option value="" disabled>Choisir…</option>
          <option v-for="c in contrats" :key="c.id" :value="c.id">{{ c.structure }} ({{ c.reference }})</option>
        </select>
      </div>
      <div class="champ">
        <label for="prevoir-jour">Jour de la collecte</label>
        <input id="prevoir-jour" v-model="prevueLe" type="date" :min="aujourdHui()" required>
      </div>
      <div class="champ">
        <label for="prevoir-note">À savoir <span class="aide">(facultatif)</span></label>
        <input id="prevoir-note" v-model="observations" maxlength="1000" placeholder="Beaucoup de draps, passer avant 10 h…">
      </div>
    </div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div class="boutons">
      <button type="submit" class="bouton" :disabled="envoi">Prévoir cette collecte</button>
      <button type="button" class="bouton bouton-discret" @click="emit('fermer')">Fermer</button>
    </div>
  </form>
</template>
