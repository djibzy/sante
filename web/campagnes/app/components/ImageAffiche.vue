<script setup lang="ts">
import type { Affiche } from '~/types/campagnes'

// L'image d'une publication de l'accueil : décor, son titre dit la même chose à côté.
defineProps<{ affiche: Affiche }>()
const base = useRuntimeConfig().public.apiCampagnes
</script>

<template>
  <img v-if="affiche.image" :src="`${base}${affiche.image}`" alt="" class="image-affiche">
</template>
