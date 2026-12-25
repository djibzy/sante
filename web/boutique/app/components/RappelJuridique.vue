<script setup lang="ts">
// Suivi interne des textes juridiques : ce qui manque et la relecture par un juriste. Affiché à
// l'équipe seulement, dans les réglages et en haut de chaque texte. `page` : ce texte seul.
const props = defineProps<{ page?: string }>()
const config = useRuntimeConfig()
const relus = computed(() => String(config.public.textesJuridiquesValides) === 'true')
const manquantes = computed(() => MENTIONS_MANQUANTES.filter(m => !props.page || m.pages.some(p => p === props.page)))
</script>

<template>
  <section v-if="!relus || manquantes.length" class="carte rappel-juridique" aria-label="Textes juridiques, pour l'équipe">
    <h2>Textes juridiques : ce qu'il reste à faire</h2>
    <p class="aide">Visible par l'équipe seulement.</p>
    <p v-if="!relus">À faire relire par un juriste.</p>
    <template v-if="manquantes.length">
      <p>À fournir. En attendant, le site n'en parle pas :</p>
      <ul>
        <li v-for="m in manquantes" :key="m.quoi">
          {{ m.quoi }}<small v-if="!page"> (<template v-for="(p, i) in m.pages" :key="p"><template v-if="i">, </template><NuxtLink :to="p">{{ NOMS_TEXTES[p] }}</NuxtLink></template>)</small>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.rappel-juridique { padding: 18px; display: grid; gap: 8px; max-width: 640px; margin: 16px 0; border-left: 4px solid var(--accent); }
.rappel-juridique h2 { margin: 0; font-size: 1.1rem; }
.rappel-juridique p, .rappel-juridique ul { margin: 0; }
.rappel-juridique ul { padding-left: 1.2em; }
</style>
