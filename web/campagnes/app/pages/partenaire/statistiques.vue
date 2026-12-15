<script setup lang="ts">
// Les statistiques de la chaîne du partenaire, pour une campagne qui lui est partagée.
useSeoMeta({ title: 'Statistiques de ma chaîne', robots: 'noindex' })
const route = useRoute()
const reference = computed(() => String(route.query.campagne ?? ''))
const { quandPret } = useMoi()
const pret = ref(false)
quandPret(() => {
  pret.value = true
}, ['partenaire'])
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="['partenaire']">
      <p><NuxtLink to="/partenaire">← Espace partenaire</NuxtLink></p>
      <h1>Statistiques de ma chaîne</h1>
      <p v-if="!reference" class="alerte alerte-erreur" role="alert">Choisissez une campagne depuis votre espace.</p>
      <StatistiquesChaine v-else-if="pret" :reference="reference" />
    </AccesRole>
  </section>
</template>
