<script setup lang="ts">
useSeoMeta({ title: 'Proposer une annonce', robots: 'noindex' })
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte>
      <p><NuxtLink to="/espace">Mon espace</NuxtLink></p>
      <h1>Proposer une annonce</h1>
      <MesAnnonces />
    </AccesCompte>
  </section>
</template>
