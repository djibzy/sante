<script setup lang="ts">
useSeoMeta({ title: 'Mentions légales', robots: 'noindex' })
const { numero: numeroWhatsapp } = await useWhatsapp()
const whatsapp = computed(() => (numeroWhatsapp.value ? `+${numeroWhatsapp.value}` : null))
</script>

<template>
  <PageJuridique titre="Mentions légales" mise-a-jour="13 novembre 2026">
    <h2>Éditeur</h2>
    <p>
      Bibou est une marque de Yasal Santé, dont le siège est à Bamako.
    </p>
    <p>
      Contact : <template v-if="whatsapp">WhatsApp {{ formaterTelephone(whatsapp) }}, ou </template>la page
      <NuxtLink to="/contact">Nous contacter</NuxtLink>.
    </p>

    <h2>Propriété intellectuelle</h2>
    <p>
      Les marques Bibou et Yasal Santé, les logos, les textes et les photos du site appartiennent
      à Yasal Santé. Toute reproduction demande son accord écrit.
    </p>

    <h2>Données personnelles</h2>
    <p>
      Voir la <NuxtLink to="/confidentialite">politique de confidentialité</NuxtLink>.
    </p>
  </PageJuridique>
</template>
