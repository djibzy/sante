<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'

// Ce qui complète cette rubrique, dans mes espaces : on passe de l'une à l'autre sans repasser par
// l'accueil.
const props = defineProps<{ rubrique: Rubrique }>()
const { reference, campagne } = useCampagne()
const { ouvre, ouvreRubrique } = useMoi()
interface Lien { cle: string; nom: string; vers: RouteLocationRaw }
const liens = computed(() => ficheRubrique(props.rubrique).voisines.flatMap((cle): Lien[] => {
  if (estRubrique(cle)) {
    if (!ouvreRubrique(cle) || (ficheRubrique(cle).digital && campagne.value?.mode === 'physique')) return []
    return [{ cle, nom: RUBRIQUES[cle].nom, vers: adresseRubrique(reference.value, cle) }]
  }
  if (!estEspace(cle) || !ouvre(cle)) return []
  return [{ cle, nom: ESPACES[cle].nom, vers: { path: adressePage(reference.value, cle), query: {} } }]
}))
</script>

<template>
  <nav v-if="liens.length" class="voir-aussi" aria-label="Voir aussi">
    <strong>Voir aussi</strong>
    <NuxtLink v-for="l in liens" :key="l.cle" :to="l.vers">{{ l.nom }}</NuxtLink>
  </nav>
</template>

<style scoped>
.voir-aussi { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; margin: 24px 0 8px; padding-top: 14px; border-top: 1px solid var(--bordure); }
.voir-aussi a { display: inline-flex; align-items: center; min-height: 42px; padding: 0 14px; border-radius: 999px; border: 1.5px solid var(--bordure); background: var(--surface); font-weight: 650; text-decoration: none; }
.voir-aussi a:hover { border-color: var(--primaire); }
</style>
