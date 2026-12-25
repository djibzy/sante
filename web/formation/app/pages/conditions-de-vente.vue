<script setup lang="ts">
useSeoMeta({ title: 'Conditions de vente', robots: 'noindex' })
const { reglages, erreur } = useReglagesPublics()
</script>

<template>
  <section class="conteneur etroit">
    <h1>Conditions de vente des packs</h1>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-else-if="!reglages" class="aide" role="status">Chargement…</p>
    <p v-else class="texte">{{ reglages.conditions_vente || 'Aucun pack payant n\'est en vente pour le moment.' }}</p>
    <p><NuxtLink to="/packs">Voir les packs</NuxtLink></p>
  </section>
</template>

<style scoped>
.texte { white-space: pre-line; overflow-wrap: anywhere; }
</style>
