<script setup lang="ts">
import type { Proposition } from '~/types/campagnes'

// Dans l'espace du partenaire : ce que sa structure a proposé, et les réponses.
const { appeler } = useApiCampagnes()
const propositions = ref<Proposition[]>([])
const erreur = ref('')
async function charger() {
  try {
    propositions.value = await appeler<Proposition[]>('/api/v1/espace-partenaire/propositions')
  } catch (e) {
    erreur.value = messageApi(e)
  }
}
async function retirer(p: Proposition) {
  erreur.value = ''
  try {
    await appeler(`/api/v1/espace-partenaire/propositions/${p.id}/retrait`, { method: 'POST' })
  } catch (e) {
    erreur.value = messageApi(e)
  }
  await charger()
}
onMounted(charger)
</script>

<template>
  <section v-if="propositions.length || erreur" class="mes-propositions" aria-labelledby="titre-propositions">
    <h2 id="titre-propositions">Vos participations</h2>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <div class="liste-cartes">
      <div v-for="p in propositions" :key="p.id" class="carte">
        <CarteProposition :proposition="p" />
        <button v-if="p.statut === 'en_attente'" type="button" class="bouton bouton-discret retirer" :aria-label="`Retirer « ${p.mission?.titre ?? p.nom} »`" @click="retirer(p)">Retirer</button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.mes-propositions { margin: 18px 0; }
h2 { margin: 0 0 8px; font-size: 1.2rem; }
.retirer { padding-inline: 0; }
</style>
