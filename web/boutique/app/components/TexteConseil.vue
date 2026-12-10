<script setup lang="ts">
// Corps d'un conseil, affiché bloc par bloc (aucun HTML venu de la saisie).
const props = defineProps<{ corps: string }>()
const blocs = computed(() => blocsTexte(props.corps))
</script>

<template>
  <div class="texte-conseil">
    <template v-for="(b, i) in blocs" :key="i">
      <h2 v-if="b.type === 'titre'">{{ b.texte }}</h2>
      <ul v-else-if="b.type === 'liste'"><li v-for="(e, j) in b.elements" :key="j">{{ e }}</li></ul>
      <p v-else>{{ b.texte }}</p>
    </template>
  </div>
</template>

<style scoped>
.texte-conseil { max-width: 68ch; }
.texte-conseil h2 { font-size: 1.25rem; margin: 1.4em 0 0.4em; }
.texte-conseil p, .texte-conseil ul { margin: 0 0 1em; }
.texte-conseil li { margin-bottom: 0.3em; }
</style>
