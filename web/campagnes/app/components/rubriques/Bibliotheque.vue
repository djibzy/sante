<script setup lang="ts">
// La Bibliothèque de la campagne, côté équipe : ce que voient les bénévoles et les partenaires.
// Les versions, la validation et le calendrier des textes restent dans « Textes ».
const { reference, campagne, chargerCampagne } = useCampagne()
useSeoMeta({ title: 'Bibliothèque', robots: 'noindex' })
const { quandPret, pilote } = useMoi()
const pret = ref(false)
quandPret(async () => {
  await chargerCampagne()
  pret.value = true
}, COORDINATION)
</script>

<template>
  <div class="rubrique">
    <AccesRole :roles="COORDINATION">
      <h2>Bibliothèque</h2>
      <p class="aide">
        Ce qui est publié, par chaîne : YASAL, puis chaque partenaire. Les bénévoles et les partenaires le lisent et le téléchargent sans prendre de mission.
        <template v-if="pilote"> Pour corriger un texte ou suivre ses versions : <NuxtLink :to="adresseRubrique(reference, 'textes')">Textes</NuxtLink>.</template>
      </p>
      <ListeBibliotheque v-if="pret" :reference="reference" />
    </AccesRole>
  </div>
</template>
