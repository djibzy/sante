<script setup lang="ts">
import type { DemandeResume, Statut } from '~/types/professionnels'

// La file des diplômes à vérifier. La gestion, qui ne les voit pas, va à ses annonces.
useSeoMeta({ title: 'Diplômes à vérifier', robots: 'noindex' })
const { appeler } = useApiProfessionnels()
const { estModerateur } = useEquipe()
const statut = ref<Statut>('en_attente')
const demandes = ref<DemandeResume[]>([])
const { erreur, charge, ouvrir } = useActions(async () => {
  demandes.value = await appeler<DemandeResume[]>('/api/v1/equipe/demandes', { query: { statut: statut.value } })
})
async function entrer() {
  if (estModerateur.value) await ouvrir()
  else await navigateTo('/equipe/annonces', { replace: true })
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte equipe @pret="entrer">
      <OngletsEquipe />
      <h1>Diplômes</h1>
      <div class="onglets" role="group" aria-label="État des demandes">
        <button v-for="(nom, cle) in STATUTS" :key="cle" type="button" :aria-pressed="statut === cle" @click="statut = cle; ouvrir()">{{ nom }}</button>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-else-if="charge && !demandes.length">{{ statut === 'en_attente' ? 'Aucun diplôme à vérifier.' : 'Personne dans cette liste.' }}</p>
      <ul class="liste-simple">
        <li v-for="d in demandes" :key="d.id" class="carte ligne">
          <span><strong>{{ d.nom }}</strong><br><span class="aide">{{ nomMetier(d.metier) }} · {{ d.lieu_travail }}, {{ d.ville }}<br>Demande du {{ formaterDateHeure(d.demande_le) }}</span></span>
          <NuxtLink :to="`/equipe/demandes/${d.id}`" class="bouton" :aria-label="`Ouvrir la demande de ${d.nom}`">Ouvrir</NuxtLink>
        </li>
      </ul>
    </AccesCompte>
  </section>
</template>

<style scoped>
.ligne { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; padding: 14px 16px; }
</style>
