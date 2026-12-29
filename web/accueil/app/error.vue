<script setup lang="ts">
import type { NuxtError } from '#app'

const props = defineProps<{ error: NuxtError }>()
const introuvable = computed(() => props.error.statusCode === 404)
</script>

<template>
  <div class="page">
    <CharteBandeauEssai />
    <EnTete />
    <main class="conteneur erreur">
      <h1>{{ introuvable ? 'Page introuvable' : 'Une erreur est survenue' }}</h1>
      <p>{{ introuvable ? "Cette page n'existe pas ou n'est plus disponible." : 'Réessayez dans un instant.' }}</p>
      <button type="button" class="bouton" @click="clearError({ redirect: '/' })">Retour à l'accueil</button>
    </main>
    <PiedAccueil />
  </div>
</template>

<style scoped>
.page { min-height: 100vh; display: flex; flex-direction: column; }
.erreur { flex: 1; padding-block: 64px; text-align: center; }
.erreur p { margin: 16px 0 24px; }
</style>
