<script setup lang="ts">
import type { Rapprochement } from '~/types/formation'

// Coller la liste de l'école, la comparer aux demandes, accepter tout le monde d'un coup. La liste
// n'est pas gardée.
const props = defineProps<{ promotion: string, envoi: boolean }>()
const emit = defineEmits<{ agir: [action: () => Promise<string>] }>()
const { appeler } = useApiFormation()
const liste = ref('')
const resultat = ref<Rapprochement | null>(null)
const coches = ref<string[]>([])
const ACCORDS = { exact: 'Dans la liste', proche: 'Ressemble à', absent: 'Pas dans la liste' }

const comparer = () => emit('agir', async () => {
  const noms = liste.value.split(/[\r\n;\t]+/).map(n => n.trim()).filter(Boolean)
  resultat.value = await appeler<Rapprochement>(`/api/v1/equipe/promotions/${props.promotion}/rapprochement`, { method: 'POST', body: { noms } })
  coches.value = resultat.value.demandes.filter(d => d.accord === 'exact').map(d => d.inscription_id)
  return ''
})
const accepter = () => emit('agir', async () => {
  const inscriptions = coches.value
  await appeler(`/api/v1/equipe/promotions/${props.promotion}/acceptation`, { method: 'POST', body: { inscriptions } })
  resultat.value = null
  return inscriptions.length > 1 ? `${inscriptions.length} étudiants entrent dans la promotion.` : 'Un étudiant entre dans la promotion.'
})
</script>

<template>
  <details>
    <summary>Comparer avec la liste de la classe</summary>
    <div v-if="!resultat">
      <div class="champ">
        <label for="liste-classe">Collez les noms, un par ligne</label>
        <textarea id="liste-classe" v-model="liste" rows="6" />
        <span class="aide">La liste sert à comparer, elle n'est pas gardée.</span>
      </div>
      <button type="button" class="bouton bouton-secondaire" :disabled="envoi || !liste.trim()" @click="comparer">Comparer</button>
    </div>
    <form v-else @submit.prevent="accepter">
      <label v-for="d in resultat.demandes" :key="d.inscription_id" class="case">
        <input v-model="coches" type="checkbox" :value="d.inscription_id">
        <span>{{ d.nom }}<br><span class="aide">{{ ACCORDS[d.accord] }}{{ d.accord === 'proche' ? ` « ${d.trouve} »` : '' }}</span></span>
      </label>
      <p v-if="resultat.sans_demande.length" class="aide">Pas encore inscrits ({{ resultat.sans_demande.length }}) : {{ resultat.sans_demande.join(', ') }}.</p>
      <div class="boutons">
        <button type="submit" class="bouton" :disabled="envoi || !coches.length">Accepter {{ coches.length > 1 ? `les ${coches.length} cochés` : 'la personne cochée' }}</button>
        <button type="button" class="bouton bouton-discret" @click="resultat = null">Changer la liste</button>
      </div>
    </form>
  </details>
</template>

<style scoped>
details { margin-bottom: 14px; }
summary { cursor: pointer; font-weight: 650; padding: 8px 0; }
</style>
