<script setup lang="ts">
import type { FactureStructure } from '~/types/prestations'
import { classeFacture } from '~/types/prestations'

// Une facture reçue par lien : le montant, l'échéance, le PDF.
useSeoMeta({ title: 'Ma facture', robots: 'noindex' })
const route = useRoute()
const reference = computed(() => String(route.params.reference))
const { cle, donnees: facture, erreur, pdf } = usePageDuLien<FactureStructure>(() => `/api/v1/facture/${reference.value}`)
</script>

<template>
  <section class="conteneur page-facture">
    <h1>Facture {{ reference }}</h1>
    <p v-if="!cle" class="alerte alerte-erreur" role="alert">Ce lien est incomplet. Ouvrez-le depuis le message que nous vous avons envoyé.</p>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <article v-if="facture" class="carte annexe pile">
      <p>{{ facture.structure }}, {{ facture.libelle_mois }}</p>
      <p class="montant">{{ formaterFcfa(facture.montant) }}</p>
      <p><span :class="classeFacture(facture.etat)">{{ facture.libelle_etat }}</span></p>
      <p v-if="facture.paye && facture.reste">Déjà payé : {{ formaterFcfa(facture.paye) }}. Reste {{ formaterFcfa(facture.reste) }}.</p>
      <p v-if="facture.reste">À régler avant le {{ formaterDate(facture.echeance_le) }}.</p>
      <p><a :href="pdf(`/api/v1/facture/${reference}.pdf`)" class="bouton">Ouvrir la facture (PDF)</a></p>
    </article>
  </section>
</template>

<style scoped>
.page-facture { max-width: 560px; }
.montant { font-size: 1.8rem; font-weight: 800; }
</style>
