<script setup lang="ts">
import type { NuxtError } from '#app'

const props = defineProps<{ error: NuxtError }>()
const introuvable = computed(() => props.error.statusCode === 404)
</script>

<template>
  <NuxtLayout>
    <div class="carte vide">
      <h1>{{ introuvable ? 'Cette page n\'existe pas' : 'La page n\'a pas pu s\'ouvrir' }}</h1>
      <p>{{ introuvable ? 'Le produit ou la boutique n\'est peut-être plus en vente.' : 'Vérifiez votre connexion, puis réessayez.' }}</p>
      <button type="button" class="bouton" @click="clearError({ redirect: '/' })">Aller à l'accueil</button>
    </div>
  </NuxtLayout>
</template>
