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
      <p class="aide">Le partenaire voit les mêmes chiffres pour sa chaîne.</p>
      <StatistiquesChaine v-if="pret" :reference="reference" />
    </AccesRole>
  </div>
</template>
