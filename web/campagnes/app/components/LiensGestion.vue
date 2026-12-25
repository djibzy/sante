<script setup lang="ts">
// Les pages de gestion communes à toutes les campagnes, selon mes droits : rangées dans mon espace,
// pour ne pas encombrer les écrans du quotidien.
const { moi, pilote, ouvre } = useMoi()
</script>

<template>
  <NuxtLink v-if="moi?.gere_les_acces" to="/acces">Accès</NuxtLink>
  <NuxtLink v-if="pilote && (ouvre('cadrage') || ouvre('budget'))" to="/structures">Structures</NuxtLink>
  <NuxtLink v-if="ouvre('cadrage') || ouvre('publications') || moi?.role === 'responsable_benevoles'" to="/journees">Journées mondiales</NuxtLink>
  <NuxtLink v-if="moi?.role === 'proprietaire'" to="/journal">Journal</NuxtLink>
</template>
