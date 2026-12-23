<script setup lang="ts">
const route = useRoute()
const nom = computed(() => String(route.params.nom))
const cadre = computed(() => ({ collection: nom.value }))
useSeoMeta({ title: () => `Collection ${nom.value}` })
</script>

<template>
  <section class="conteneur">
    <EnteteListe :titre="`Collection ${nom}`" :description="DESCRIPTIONS_COLLECTIONS[nom]" :parent="{ nom: 'Collection', lien: '/collection' }" />
    <ListeProduits :key="nom" :cadre="cadre" />
    <LienGuideTailles />
  </section>
</template>
