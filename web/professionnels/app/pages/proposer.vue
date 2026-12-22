<script setup lang="ts">
import type { Annonce } from '~/types/professionnels'

useSeoMeta({ title: 'Proposer une annonce', robots: 'noindex' })
const { appeler } = useApiProfessionnels()
const { saisie, reprendre, corps } = useSaisieAnnonce()
const miennes = ref<Annonce[]>([])
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  miennes.value = await appeler<Annonce[]>('/api/v1/annonces/miennes')
})
async function envoyer() {
  const reussi = await agir(async () => {
    await appeler('/api/v1/annonces', { method: 'POST', body: corps() })
    return 'Annonce envoyée. L\'équipe la relit avant de la publier.'
  })
  if (reussi) reprendre()
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="ouvrir">
      <p><NuxtLink to="/espace">Mon espace</NuxtLink></p>
      <h1>Proposer une annonce</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <form v-if="charge" class="carte bloc" @submit.prevent="envoyer">
        <ChampsAnnonce v-model="saisie" />
        <button type="submit" class="bouton" :disabled="envoi">Envoyer à l'équipe</button>
      </form>
      <template v-if="miennes.length">
        <h2>Mes annonces</h2>
        <ul class="liste-simple">
          <li v-for="a in miennes" :key="a.id" class="carte bloc">
            <span class="pastille" :class="a.statut === 'publiee' ? 'pastille-succes' : 'pastille-attente'">{{ STATUTS_ANNONCE[a.statut] }}</span>
            <strong> {{ a.titre }}</strong>
            <span v-if="a.motif"> · {{ a.motif }}</span>
          </li>
        </ul>
      </template>
    </AccesCompte>
  </section>
</template>
