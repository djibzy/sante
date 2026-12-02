<script setup lang="ts">
import type { Campagne, Journees, Structure } from '~/types/campagnes'
import type { Cadrage } from '~/utils/cadrage'

// Ouvrir une campagne : elle naît en brouillon. Le lancement viendra après les accords.
useSeoMeta({ title: 'Ouvrir une campagne', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const structures = ref<Structure[]>([])
const journees = ref<Journees | null>(null)
const initial = ref<Cadrage>(cadrageVide())
const erreur = ref('')
const envoi = ref(false)
const { oublier } = useBrouillons()
const REPRISE = 'cadrage-nouvelle'

quandPret(async () => {
  try {
    structures.value = await appeler<Structure[]>('/api/v1/structures')
    journees.value = await appeler<Journees>('/api/v1/reference/journees')
  } catch (e) {
    erreur.value = messageApi(e)
  }
}, PILOTAGE)

async function creer(cadrage: Cadrage) {
  erreur.value = ''
  envoi.value = true
  try {
    const creee = await appeler<Campagne>('/api/v1/campagnes', { method: 'POST', body: corpsCadrage(cadrage) })
    oublier(REPRISE)
    await navigateTo(`/campagnes/${creee.reference}`)
  } catch (e) {
    initial.value = cadrage
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesRole :roles="PILOTAGE">
      <p class="sur-titre"><NuxtLink to="/campagnes">Campagnes</NuxtLink></p>
      <h1>Ouvrir une campagne</h1>
      <p class="rappel">Seul le nom est obligatoire maintenant. Le reste se complète avant le lancement : la vue d'ensemble dira ce qui manque.</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <details v-if="journees" class="carte journees">
        <summary>Journées mondiales de la santé : choisir une date d'appui</summary>
        <p class="aide">{{ journees.note }}</p>
        <ul>
          <li v-for="j in journees.journees" :key="`${j.date}-${j.nom}`"><strong>{{ j.date }}</strong> · {{ j.nom }}</li>
        </ul>
      </details>
      <FormulaireCadrage :initial="initial" :structures="structures" libelle="Créer la campagne" :envoi="envoi" :reprise="REPRISE" @enregistrer="creer">
        <NuxtLink to="/campagnes" class="bouton bouton-discret">Annuler</NuxtLink>
      </FormulaireCadrage>
    </AccesRole>
  </section>
</template>

<style scoped>
.etroit { max-width: 820px; }
h1 { font-size: 1.6rem; }
.journees { padding: 12px 16px; margin-bottom: 14px; }
.journees summary { cursor: pointer; font-weight: 600; }
.journees ul { margin: 8px 0 0; padding-left: 1.2em; columns: 2 280px; }
.journees li { break-inside: avoid; margin-bottom: 2px; }
</style>
