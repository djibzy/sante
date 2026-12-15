<script setup lang="ts">
// Les statistiques des chaînes de la campagne : YASAL et chaque partenaire qui publie.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Statistiques', robots: 'noindex' })
const { quandPret } = useMoi()
const pret = ref(false)
quandPret(async () => {
  await chargerCampagne()
  pret.value = true
}, PILOTAGE)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="PILOTAGE">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <h2>Statistiques des chaînes</h2>
      <p class="aide">Ce que les missions de chaque chaîne ont produit : vues, réactions, publications, bénévoles. Le partenaire voit les mêmes chiffres pour sa chaîne.</p>
      <StatistiquesChaine v-if="pret" :reference="reference" />
    </AccesRole>
  </section>
</template>
