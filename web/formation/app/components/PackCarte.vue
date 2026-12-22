<script setup lang="ts">
import type { Pack } from '~/types/formation'

// Un pack tel qu'il se vend : ce qu'il contient vraiment aujourd'hui, son prix, sa durée.
const props = defineProps<{ pack: Pack }>()
const contenu = computed(() => [
  props.pack.questions && `${compter(props.pack.questions, 'question')} avec leur correction`,
  props.pack.examens && compter(props.pack.examens, 'examen blanc'),
].filter(Boolean))
</script>

<template>
  <article class="carte bloc">
    <h2>{{ pack.titre }}</h2>
    <p class="aide">{{ pack.filiere }}</p>
    <p class="prix"><span class="chiffre">{{ pack.prix_fcfa ? formaterFcfa(pack.prix_fcfa) : 'Gratuit' }}</span> pour {{ compter(pack.duree_jours, 'jour') }}</p>
    <p v-if="pack.description" class="description">{{ pack.description }}</p>
    <ul v-if="contenu.length"><li v-for="c in contenu" :key="String(c)">{{ c }}</li></ul>
    <slot />
  </article>
</template>

<style scoped>
.carte { margin: 0; }
h2 + .aide { margin: 0; }
.prix { margin: 10px 0; }
.chiffre { font-size: 1.6rem; white-space: nowrap; }
.description { white-space: pre-line; }
</style>
