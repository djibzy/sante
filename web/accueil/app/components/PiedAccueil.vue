<script setup lang="ts">
// Pied de page de l'accueil : les pages utiles, les outils, puis le logo et le copyright.
const { boutique } = useEspaces()
</script>

<template>
  <footer class="pied sur-fonce">
    <div class="conteneur">
      <nav class="pages" aria-label="Pied de page">
        <NuxtLink to="/ecrire">Écrire à l'équipe</NuxtLink>
        <a :href="boutique('/mentions-legales')">Mentions légales</a>
        <a :href="boutique('/confidentialite')">Confidentialité</a>
      </nav>
      <CharteOutils />
      <CharteSignature />
    </div>
  </footer>
</template>

<style scoped>
.pied { background: var(--banco); color: #d9cfc2; padding: 28px 0 1rem; }
.pages { display: flex; flex-wrap: wrap; gap: 0 26px; }
.pages a { display: inline-flex; align-items: center; min-height: 44px; color: var(--or-clair); }
</style>
