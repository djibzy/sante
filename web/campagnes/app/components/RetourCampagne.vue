<script setup lang="ts">
import type { Espace } from '~/types/campagnes'

// Une page commune à toutes les campagnes, ouverte depuis l'une d'elles (`?campagne=CA-12`) : le
// chemin de retour vers l'espace d'où l'on vient.
const props = defineProps<{ espace: Espace }>()
const route = useRoute()
const { ouvre } = useMoi()
const reference = computed(() => /^CA-\d+$/i.exec(String(route.query.campagne ?? ''))?.[0].toUpperCase() ?? '')
</script>

<template>
  <p v-if="reference && ouvre(props.espace)" class="retour-campagne">
    <NuxtLink :to="adressePage(reference, props.espace)">← {{ ESPACES[props.espace].nom }}</NuxtLink>
  </p>
</template>

<style scoped>
.retour-campagne { margin: -8px 0 0; font-weight: 650; }
.retour-campagne a { display: inline-flex; align-items: center; min-height: 44px; text-decoration: none; }
.retour-campagne a:hover { text-decoration: underline; }
</style>
