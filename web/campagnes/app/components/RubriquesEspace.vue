<script setup lang="ts">
import type { Espace } from '~/types/campagnes'

// Les rubriques d'un espace : une ligne à toucher, son nom et à quoi elle sert. `aussi` ajoute
// celles qu'un responsable des bénévoles lit ailleurs.
const props = defineProps<{ espace: Espace }>()
const { reference, campagne } = useCampagne()
const { ouvre, ouvreRubrique, moi } = useMoi()
const admise = (r: Rubrique) => ouvreRubrique(r) && !(ficheRubrique(r).digital && campagne.value?.mode === 'physique')
const rubriques = computed(() => CLES_RUBRIQUES.filter((r) => {
  const f = ficheRubrique(r)
  // Une rubrique d'un espace qui m'est fermé, mais qui sert aussi au mien, se range ici.
  return admise(r) && (f.page === props.espace || (f.aussi === props.espace && !ouvre(f.page)))
}))
const aLire = computed(() => props.espace === 'benevoles' && moi.value?.role === 'responsable_benevoles'
  ? LUES_PAR_LE_RESPONSABLE.filter(admise)
  : [])
</script>

<template>
  <nav aria-label="Rubriques de cet espace">
    <ul class="liens-rubriques">
      <li v-for="r in rubriques" :key="r">
        <NuxtLink :to="adresseRubrique(reference, r)" class="carte"><strong>{{ RUBRIQUES[r].nom }}</strong><span class="aide">{{ RUBRIQUES[r].aide }}</span></NuxtLink>
      </li>
      <slot />
    </ul>
    <template v-if="aLire.length">
      <h2>À consulter</h2>
      <ul class="liens-rubriques">
        <li v-for="r in aLire" :key="r">
          <NuxtLink :to="adresseRubrique(reference, r)" class="carte"><strong>{{ RUBRIQUES[r].nom }}</strong><span class="aide">{{ RUBRIQUES[r].aide }}</span></NuxtLink>
        </li>
      </ul>
    </template>
  </nav>
</template>

<style scoped>
h2 { font-size: 1.15rem; margin: 18px 0 0; }
.liens-rubriques { margin: 10px 0; }
</style>
