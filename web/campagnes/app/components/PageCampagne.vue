<script setup lang="ts">
import {
  LazyRubriquesAccueilEquipe, LazyRubriquesAccueilJour, LazyRubriquesAccueilPreparation, LazyRubriquesAccueilPublier,
  LazyRubriquesAccueilResultats, LazyRubriquesActivites, LazyRubriquesBibliotheque, LazyRubriquesBilan,
  LazyRubriquesCadrage, LazyRubriquesCalendrier, LazyRubriquesEvenements, LazyRubriquesFichiers, LazyRubriquesIndicateurs, LazyRubriquesJournee,
  LazyRubriquesMissions, LazyRubriquesMoyens, LazyRubriquesNiveaux, LazyRubriquesPlan, LazyRubriquesPresences,
  LazyRubriquesRapport, LazyRubriquesReleves, LazyRubriquesSignalements, LazyRubriquesStatistiques, LazyRubriquesTextes,
} from '#components'

// Un espace d'une campagne (ou sa vue d'ensemble) : l'en-tête et son retour, puis l'essentiel de
// l'espace, ou la rubrique demandée (`?voir=releves`) et ce qui la complète. Qui n'a qu'un espace y
// arrive directement. Une rubrique ne se charge qu'à l'ouverture.
const props = defineProps<{ page: PageEquipe }>()
const route = useRoute()
const { reference, campagne, erreurCampagne } = useCampagne()

const { espaces, ouvre, ouvreRubrique, moi } = useMoi()

const ACCUEILS: Record<PageEquipe, Component> = {
  '': LazyRubriquesAccueilJour,
  'cadrage': LazyRubriquesAccueilPreparation,
  'publications': LazyRubriquesAccueilPublier,
  'benevoles': LazyRubriquesAccueilEquipe,
  'budget': LazyRubriquesMoyens,
  'resultats': LazyRubriquesAccueilResultats,
}
const COMPOSANTS: Record<Rubrique, Component> = {
  journee: LazyRubriquesJournee,
  evenements: LazyRubriquesEvenements,
  releves: LazyRubriquesReleves,
  signalements: LazyRubriquesSignalements,
  calendrier: LazyRubriquesCalendrier,
  activites: LazyRubriquesActivites,
  missions: LazyRubriquesMissions,
  presences: LazyRubriquesPresences,
  niveaux: LazyRubriquesNiveaux,
  indicateurs: LazyRubriquesIndicateurs,
  statistiques: LazyRubriquesStatistiques,
  rapport: LazyRubriquesRapport,
  bilan: LazyRubriquesBilan,
  cadrage: LazyRubriquesCadrage,
  plan: LazyRubriquesPlan,
  textes: LazyRubriquesTextes,
  bibliotheque: LazyRubriquesBibliotheque,
  fichiers: LazyRubriquesFichiers,
}
const rubrique = computed(() => {
  const voir = route.query.voir
  return estRubrique(voir) && RUBRIQUES[voir].page === props.page ? voir : null
})
const permis = computed(() => rubrique.value ? ouvreRubrique(rubrique.value) : !props.page || ouvre(props.page))

// Un seul espace : la vue d'ensemble ne lui apprendrait rien, il entre droit dans le sien.
watch([() => props.page, () => moi.value?.role, espaces], () => {
  const seul = espaces.value.length === 1 ? espaces.value[0] : undefined
  if (!props.page && seul && !moi.value?.second_facteur_manquant)
    navigateTo({ path: adressePage(reference.value, seul), query: route.query }, { replace: true })
}, { immediate: import.meta.client })
useHead({ meta: [{ name: 'robots', content: 'noindex' }] })
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" :page="page" :rubrique="rubrique" />
      <template v-if="permis">
        <component :is="rubrique ? COMPOSANTS[rubrique] : ACCUEILS[page]" v-if="page || espaces.length > 1" :key="`${reference}-${rubrique ?? page}`" />
        <VoirAussi v-if="rubrique" :rubrique="rubrique" />
      </template>
      <div v-else class="carte ferme">
        <h2>Écran réservé</h2>
        <p>Votre accès ouvre : {{ espaces.map(e => ESPACES[e].nom).join(', ') }}. Pour en avoir un autre, demandez au propriétaire de la campagne.</p>
        <NuxtLink :to="adressePage(reference)" class="bouton">Retour à mon espace</NuxtLink>
      </div>
    </AccesRole>
  </section>
</template>

<style scoped>
.ferme { max-width: 540px; display: grid; justify-items: start; gap: 8px; }
.ferme h2, .ferme p { margin: 0; }
</style>
