<script setup lang="ts">
useSeoMeta({ title: 'Canal privé', robots: 'noindex' })
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte>
      <p><NuxtLink to="/espace">Mon espace</NuxtLink></p>
      <h1>Canal privé</h1>
      <FilMessages />
    </AccesCompte>
  </section>
</template>
