<script setup lang="ts">
import {
  LazyRubriquesAccueilEquipe, LazyRubriquesAccueilJour, LazyRubriquesAccueilPreparation, LazyRubriquesAccueilPublier,
  LazyRubriquesAccueilResultats, LazyRubriquesActivites, LazyRubriquesBibliotheque, LazyRubriquesBilan,
  LazyRubriquesCadrage, LazyRubriquesCalendrier, LazyRubriquesFichiers, LazyRubriquesIndicateurs, LazyRubriquesJournee,
  LazyRubriquesMissions, LazyRubriquesMoyens, LazyRubriquesNiveaux, LazyRubriquesPlan, LazyRubriquesPresences,
  LazyRubriquesReleves, LazyRubriquesSignalements, LazyRubriquesStatistiques, LazyRubriquesTextes,
} from '#components'

// Une des cinq pages d'une campagne : l'en-tête et ses onglets, puis l'essentiel de la page, ou la
// rubrique demandée (`?voir=releves`) avec un retour. Une rubrique ne se charge qu'à l'ouverture.
const props = defineProps<{ page: PageEquipe }>()
const route = useRoute()
const { reference, campagne, erreurCampagne } = useCampagne()

const ACCUEILS: Record<PageEquipe, Component> = {
  '': LazyRubriquesAccueilJour,
  'publier': LazyRubriquesAccueilPublier,
  'equipe': LazyRubriquesAccueilEquipe,
  'resultats': LazyRubriquesAccueilResultats,
  'preparation': LazyRubriquesAccueilPreparation,
}
const COMPOSANTS: Record<Rubrique, Component> = {
  journee: LazyRubriquesJournee,
  releves: LazyRubriquesReleves,
  signalements: LazyRubriquesSignalements,
  calendrier: LazyRubriquesCalendrier,
  activites: LazyRubriquesActivites,
  missions: LazyRubriquesMissions,
  presences: LazyRubriquesPresences,
  niveaux: LazyRubriquesNiveaux,
  indicateurs: LazyRubriquesIndicateurs,
  statistiques: LazyRubriquesStatistiques,
  bilan: LazyRubriquesBilan,
  cadrage: LazyRubriquesCadrage,
  plan: LazyRubriquesPlan,
  textes: LazyRubriquesTextes,
  bibliotheque: LazyRubriquesBibliotheque,
  fichiers: LazyRubriquesFichiers,
  moyens: LazyRubriquesMoyens,
}
const rubrique = computed(() => rubriqueDe(props.page, route.query.voir))
useHead({ meta: [{ name: 'robots', content: 'noindex' }] })
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" :page="page" />
      <p v-if="rubrique" class="fil-retour"><NuxtLink :to="adressePage(reference, page)">← {{ PAGES_EQUIPE[page] }}</NuxtLink></p>
      <component :is="rubrique ? COMPOSANTS[rubrique] : ACCUEILS[page]" :key="`${reference}-${rubrique ?? page}`" />
    </AccesRole>
  </section>
</template>

<style scoped>
.fil-retour { margin: 0 0 10px; font-weight: 600; }
.fil-retour a { display: inline-flex; align-items: center; min-height: 40px; }
</style>
