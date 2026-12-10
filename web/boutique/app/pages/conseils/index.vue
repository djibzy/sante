<script setup lang="ts">
import type { ConseilResume } from '~/types/conseils'

useSeoMeta({
  title: 'Conseils',
  description: 'Entretenir sa blouse, choisir sa taille, préparer son logo pour la broderie : les conseils de Bibou pour les soignants.',
})
const { data: conseils } = await useBoutiqueFetch<ConseilResume[]>('/api/v1/conseils')
</script>

<template>
  <section class="conteneur">
    <EnteteListe titre="Conseils" description="Tenues, tailles, entretien, broderie : nos conseils pratiques." />
    <CartesConseils v-if="conseils?.length" :conseils="conseils" class="liste" />
    <p v-else class="aide liste">Nos premiers conseils arrivent bientôt.</p>
  </section>
</template>

<style scoped>
.liste { margin-top: 20px; }
</style>
