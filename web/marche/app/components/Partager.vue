<script setup lang="ts">
// Le partage commun à tous les sites, avec la photo du produit ou de la boutique pour le statut.
defineProps<{ titre: string, detail: string, photo?: string | null }>()
const photoAbsolue = useAdressePhoto()
</script>

<template>
  <ChartePartager :titre="titre" :detail="detail" :photo="photo ? photoAbsolue(photo) : null" />
</template>
