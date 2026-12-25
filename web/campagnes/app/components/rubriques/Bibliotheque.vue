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
      <p class="aide">
        Tout ce qui est publié, ouvert aux bénévoles et aux partenaires.
        <template v-if="pilote"> Corriger un texte : <NuxtLink :to="adresseRubrique(reference, 'textes')">Textes</NuxtLink>.</template>
      </p>
      <ListeBibliotheque v-if="pret" :reference="reference" />
    </AccesRole>
  </div>
</template>
