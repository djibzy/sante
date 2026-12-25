<script setup lang="ts">
// Cadre des textes juridiques. Le suivi (relecture, mentions à fournir) reste interne : seule
// l'équipe connectée le voit.
defineProps<{ titre: string, miseAJour: string }>()
const route = useRoute()
const { verifie, estGestionnaire } = useEquipe()
</script>

<template>
  <article class="conteneur juridique">
    <h1>{{ titre }}</h1>
    <p class="aide">Mise à jour le {{ miseAJour }}.</p>
    <RappelJuridique v-if="verifie && estGestionnaire" :page="route.path" />
    <slot />
  </article>
</template>

<style scoped>
.juridique { max-width: 760px; padding-top: 24px; padding-bottom: 24px; }
.juridique :deep(h2) { font-size: 1.2rem; margin: 28px 0 8px; }
.juridique :deep(p), .juridique :deep(li) { line-height: 1.6; }
.juridique :deep(ul) { padding-left: 1.2em; }
.juridique :deep(table) { border-collapse: collapse; width: 100%; font-size: 0.95rem; }
.juridique :deep(th), .juridique :deep(td) { text-align: left; padding: 6px 8px 6px 0; border-bottom: 1px solid var(--bordure); vertical-align: top; }
</style>
