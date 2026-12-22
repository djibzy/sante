<script setup lang="ts">
import type { Proposition } from '~/types/formation'

// Un étudiant propose une question. L'équipe la retient ou non ; retenue, elle entre dans un
// brouillon que le professionnel de santé relit comme les autres.
useSeoMeta({ title: 'Proposer une question', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const question = ref(questionVierge())
const propositions = ref<Proposition[]>([])
const chemin = `/api/v1/promotions/${id}/propositions`
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  propositions.value = await appeler<Proposition[]>(chemin)
})

async function envoyer() {
  const body = nettoyerQuestion(question.value)
  const probleme = problemeQuestion(body)
  if (probleme) {
    message.value = ''
    erreur.value = probleme.charAt(0).toUpperCase() + probleme.slice(1)
    return
  }
  const reussi = await agir(async () => {
    await appeler(chemin, { method: 'POST', body: { ...body } })
    return 'Question envoyée. L\'équipe va la lire.'
  })
  if (reussi) question.value = questionVierge()
}
const ETATS = { en_attente: 'En attente', retenue: 'Retenue', refusee: 'Non retenue' }
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="ouvrir">
      <h1>Proposer une question</h1>
      <p>Une question sur un cours ? Avec sa réponse et une courte explication, elle peut entrer dans un prochain exercice. N'y mettez jamais le cas d'un vrai patient.</p>
      <form class="carte bloc" @submit.prevent="envoyer">
        <ChampsQuestion v-model="question" :n="0" />
        <button type="submit" class="bouton" :disabled="envoi || !charge">Envoyer la question</button>
      </form>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <template v-if="propositions.length">
        <h2>Mes questions</h2>
        <ul class="miennes">
          <li v-for="p in propositions" :key="p.id" class="carte">
            <span class="pastille" :class="{ 'pastille-attente': p.statut !== 'retenue' }">{{ ETATS[p.statut] }}</span>
            <strong>{{ p.enonce }}</strong>
            <span v-if="p.motif" class="aide">{{ p.motif }}</span>
          </li>
        </ul>
      </template>
      <p><NuxtLink to="/espace">Retour à mon espace</NuxtLink></p>
    </AccesCompte>
  </section>
</template>

<style scoped>
.miennes { list-style: none; margin: 0 0 16px; padding: 0; display: grid; gap: 10px; }
.miennes li { display: grid; justify-items: start; gap: 4px; padding: 14px 16px; }
</style>
