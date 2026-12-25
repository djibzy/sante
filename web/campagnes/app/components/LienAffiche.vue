<script setup lang="ts">
import type { Affiche } from '~/types/campagnes'

// Le lien d'une publication : une page d'ici, ou un site extérieur dans un nouvel onglet.
const props = defineProps<{ affiche: Affiche }>()
const dehors = computed(() => !props.affiche.lien.startsWith('/'))
</script>

<template>
  <a v-if="dehors" :href="affiche.lien" target="_blank" rel="noopener noreferrer">{{ affiche.libelle_lien || 'En savoir plus' }}<span class="visuellement-cache"> (nouvel onglet)</span></a>
  <NuxtLink v-else :to="affiche.lien">{{ affiche.libelle_lien || 'En savoir plus' }}</NuxtLink>
</template>
