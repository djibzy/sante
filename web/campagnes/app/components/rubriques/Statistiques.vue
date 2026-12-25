<script setup lang="ts">
// Les statistiques des chaînes de la campagne : YASAL et chaque partenaire qui publie.
const { reference, campagne, chargerCampagne } = useCampagne()
useSeoMeta({ title: 'Statistiques', robots: 'noindex' })
const { quandPret } = useMoi()
const pret = ref(false)
quandPret(async () => {
  await chargerCampagne()
  pret.value = true
}, PILOTAGE)
</script>

<template>
  <div class="rubrique">
    <AccesRole :roles="PILOTAGE">
      <h2>Statistiques des chaînes</h2>
      <p class="aide">Ce que les missions de chaque chaîne ont produit : vues, réactions, publications, bénévoles. Le partenaire voit les mêmes chiffres pour sa chaîne.</p>
      <StatistiquesChaine v-if="pret" :reference="reference" />
    </AccesRole>
  </div>
</template>
