<script setup lang="ts">
import type { FicheCours } from '~/types/formation'

// Une fiche de cours, ouverte depuis une correction ou depuis la liste de la promotion.
useSeoMeta({ title: 'Fiche de cours', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const fiche = ref<FicheCours | null>(null)
const { erreur, ouvrir } = useActions(async () => { fiche.value = await appeler<FicheCours>(`/api/v1/fiches/${id}`) })
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="ouvrir">
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-else-if="!fiche" class="aide" role="status">Chargement…</p>
      <article v-else>
        <h1>{{ fiche.titre }}</h1>
        <p class="carte bloc contenu">{{ fiche.contenu }}</p>
        <p class="aide">Relue par {{ fiche.relue_par }}. Cette fiche aide à réviser, elle ne remplace pas votre cours.</p>
        <p><NuxtLink :to="`/fiches/promotion/${fiche.promotion_id}`">Toutes les fiches</NuxtLink></p>
      </article>
      <p><NuxtLink to="/espace">Retour à mon espace</NuxtLink></p>
    </AccesCompte>
  </section>
</template>

<style scoped>
.contenu { white-space: pre-line; overflow-wrap: anywhere; line-height: 1.6; }
</style>
