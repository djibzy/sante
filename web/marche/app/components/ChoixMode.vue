<script setup lang="ts">
const { mode, choisirMode } = usePanier()
</script>

<template>
  <div class="choix" role="group" aria-label="Recevoir ma commande">
    <button type="button" :aria-pressed="mode === 'livraison'" @click="choisirMode('livraison')">Livraison</button>
    <button type="button" :aria-pressed="mode === 'retrait'" @click="choisirMode('retrait')">Retrait en boutique</button>
  </div>
</template>
