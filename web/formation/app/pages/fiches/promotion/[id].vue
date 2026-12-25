<script setup lang="ts">
import type { FicheResume } from '~/types/formation'

useSeoMeta({ title: 'Fiches de cours', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const fiches = ref<FicheResume[]>([])
const { erreur, charge, ouvrir } = useActions(async () => { fiches.value = await appeler<FicheResume[]>(`/api/v1/promotions/${id}/fiches`) })
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="ouvrir">
      <h1>Fiches de cours</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-else-if="!charge" class="aide" role="status">Chargement…</p>
      <p v-else-if="!fiches.length">Aucune fiche pour le moment.</p>
      <ul v-else class="carte bloc fiches"><li v-for="f in fiches" :key="f.id"><NuxtLink :to="`/fiches/${f.id}`">{{ f.titre }}</NuxtLink></li></ul>
      <p><NuxtLink to="/espace">Retour à mon espace</NuxtLink></p>
    </AccesCompte>
  </section>
</template>

<style scoped>
.fiches { list-style: none; }
.fiches li + li { border-top: 1px solid var(--bordure); }
.fiches a { display: flex; align-items: center; min-height: 48px; font-weight: 650; }
</style>
