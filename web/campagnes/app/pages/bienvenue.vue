<script setup lang="ts">
// La page d'accueil du public, lisible aussi une fois connecté : l'équipe voit ce qu'elle publie.
useSeoMeta({ title: 'Accueil', robots: 'noindex' })
</script>

<template>
  <AccueilPublic />
</template>
