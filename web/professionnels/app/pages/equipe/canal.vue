<script setup lang="ts">
useSeoMeta({ title: 'Canal', robots: 'noindex' })
const { estModerateur } = useEquipe()
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte equipe>
      <OngletsEquipe />
      <h1>Canal privé</h1>
      <FilMessages v-if="estModerateur" equipe />
      <p v-else>Cet écran est réservé aux modérateurs.</p>
    </AccesCompte>
  </section>
</template>
