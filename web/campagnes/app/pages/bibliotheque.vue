<script setup lang="ts">
// La Bibliothèque de mes campagnes, pour un bénévole ou un partenaire : ce qui est publié, à lire
// et à télécharger sans prendre de mission. `?campagne=` la limite à une campagne.
useSeoMeta({ title: 'Bibliothèque', robots: 'noindex' })
const route = useRoute()
const { quandPret } = useMoi()
const reference = computed(() => (route.query.campagne ? String(route.query.campagne) : undefined))
const pret = ref(false)
const { moi } = useMoi()
quandPret(() => {
  // Un bénévole lit les textes depuis « Moi » : un écran de moins.
  if (moi.value?.role === 'benevole') return navigateTo('/benevole?voir=textes', { replace: true })
  pret.value = true
})
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="['proprietaire', 'direction', 'responsable_benevoles', 'benevole', 'partenaire']">
      <h1>Bibliothèque</h1>
      <p class="aide">Les textes, visuels et vidéos publiés, rangés par chaîne. Copiez, téléchargez, partagez : pas besoin de prendre une mission.</p>
      <ListeBibliotheque v-if="pret" :reference="reference" afficher-campagne />
    </AccesRole>
  </section>
</template>
