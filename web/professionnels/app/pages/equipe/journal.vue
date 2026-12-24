<script setup lang="ts">
import type { LigneJournal } from '~/types/professionnels'

useSeoMeta({ title: 'Journal', robots: 'noindex' })
const { appeler } = useApiProfessionnels()
const { estGestionnaire } = useEquipe()
const diplomes = ref(false)
const lignes = ref<LigneJournal[]>([])
const suite = ref(false)
const PAR_PAGE = 200
const lire = (avant?: string) => appeler<LigneJournal[]>('/api/v1/equipe/journal', {
  query: { ...(diplomes.value && { action: 'diplome.consulte' }), ...(avant && { avant }) },
})
const { erreur, charge, ouvrir } = useActions(async () => {
  lignes.value = await lire()
  suite.value = lignes.value.length === PAR_PAGE
})
async function plus() {
  try {
    const anciennes = await lire(lignes.value.at(-1)!.id)
    lignes.value.push(...anciennes)
    suite.value = anciennes.length === PAR_PAGE
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
</script>

<template>
  <section class="conteneur">
    <AccesCompte equipe @pret="estGestionnaire && ouvrir()">
      <OngletsEquipe />
      <h1>Journal</h1>
      <p v-if="!estGestionnaire">Cet écran est réservé à la gestion.</p>
      <template v-else>
        <p class="aide">Qui a fait quoi, les plus récentes d'abord. Rien ne peut y être modifié.</p>
        <label class="case"><input v-model="diplomes" type="checkbox" @change="ouvrir"> <span>Seulement les diplômes ouverts</span></label>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <p v-if="charge && !lignes.length">Rien pour le moment.</p>
        <div v-else class="tableau-defilant" tabindex="0" role="region" aria-label="Journal">
          <table class="tableau">
            <thead><tr><th>Quand</th><th>Quoi</th><th>Précision</th><th>Par</th><th>Concerne</th></tr></thead>
            <tbody><tr v-for="l in lignes" :key="l.id"><td class="quand">{{ formaterDateHeure(l.le) }}</td><td>{{ l.action }}</td><td>{{ l.precision }}</td><td>{{ l.acteur }}</td><td>{{ l.concerne }}</td></tr></tbody>
          </table>
        </div>
        <p v-if="suite"><button type="button" class="bouton bouton-secondaire" @click="plus">Plus anciennes</button></p>
      </template>
    </AccesCompte>
  </section>
</template>

<style scoped>
.quand { white-space: nowrap; }
</style>
