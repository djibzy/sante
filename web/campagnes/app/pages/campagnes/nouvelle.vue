<script setup lang="ts">
import type { Campagne, Journee, Journees, Structure } from '~/types/campagnes'
import type { Cadrage } from '~/utils/cadrage'

// Ouvrir une campagne : elle naît en brouillon. Le lancement viendra après les accords.
useSeoMeta({ title: 'Ouvrir une campagne', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const structures = ref<Structure[]>([])
const journee = ref<Journee | null>(null)
const route = useRoute()
const initial = ref<Cadrage>(cadrageVide())
const erreur = ref('')
const envoi = ref(false)
const { oublier } = useBrouillons()
const REPRISE = 'cadrage-nouvelle'

quandPret(async () => {
  try {
    structures.value = await appeler<Structure[]>('/api/v1/structures')
    // Venue de « Journées mondiales » : la journée choisie donne le thème de départ.
    const cle = typeof route.query.journee === 'string' ? route.query.journee : ''
    if (cle) {
      const repertoire = await appeler<Journees>('/api/v1/reference/journees')
      journee.value = repertoire.journees.find(j => j.cle === cle) ?? null
      if (journee.value && !initial.value.theme) initial.value = { ...initial.value, theme: journee.value.nom }
    }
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
    await navigateTo(adressePage(creee.reference, 'preparation'))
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
      <div v-if="journee" class="alerte alerte-info">
        Campagne autour de la <strong>{{ journee.nom }}</strong> ({{ journee.date }} {{ journee.prochaine.slice(0, 4) }}).
        Choisissez des dates qui couvrent ce jour.
      </div>
      <p v-else class="aide journees">
        Besoin d'une date d'appui ? <NuxtLink to="/journees">Voir les journées mondiales de la santé</NuxtLink>
      </p>
      <FormulaireCadrage :initial="initial" :structures="structures" libelle="Créer la campagne" :envoi="envoi" :reprise="REPRISE" @enregistrer="creer">
        <NuxtLink to="/campagnes" class="bouton bouton-discret">Annuler</NuxtLink>
      </FormulaireCadrage>
    </AccesRole>
  </section>
</template>

<style scoped>
.etroit { max-width: 820px; }
h1 { font-size: 1.6rem; }
.journees { margin-bottom: 14px; }
</style>
