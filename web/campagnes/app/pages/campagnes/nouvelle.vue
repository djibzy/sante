<script setup lang="ts">
import type { Campagne, Structure } from '~/types/campagnes'
import type { Cadrage } from '~/utils/cadrage'

// Ouvrir une campagne : elle naît en brouillon. Le lancement viendra après les accords.
useSeoMeta({ title: 'Ouvrir une campagne', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const structures = ref<Structure[]>([])
const initial = ref<Cadrage>(cadrageVide())
const erreur = ref('')
const envoi = ref(false)

quandPret(async () => {
  try {
    structures.value = await appeler<Structure[]>('/api/v1/structures')
  } catch (e) {
    erreur.value = messageApi(e)
  }
}, PILOTAGE)

async function creer(cadrage: Cadrage) {
  erreur.value = ''
  envoi.value = true
  try {
    const creee = await appeler<Campagne>('/api/v1/campagnes', { method: 'POST', body: corpsCadrage(cadrage) })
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
      <FormulaireCadrage :initial="initial" :structures="structures" libelle="Créer la campagne" :envoi="envoi" @enregistrer="creer">
        <NuxtLink to="/campagnes" class="bouton bouton-discret">Annuler</NuxtLink>
      </FormulaireCadrage>
    </AccesRole>
  </section>
</template>

<style scoped>
.etroit { max-width: 820px; }
h1 { font-size: 1.6rem; }
</style>
