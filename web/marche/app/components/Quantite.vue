<script setup lang="ts">
// Moins, la quantité, plus. À 0, l'article sort du panier.
const quantite = defineModel<number>({ required: true })
withDefaults(defineProps<{ nom: string, min?: number }>(), { min: 0 })
</script>

<template>
  <div class="quantite" role="group" :aria-label="`Quantité : ${nom}`">
    <button type="button" :disabled="quantite <= min" :aria-label="quantite === 1 && min === 0 ? `Retirer ${nom}` : 'Un de moins'" @click="quantite--">−</button>
    <output aria-live="polite">{{ quantite }}</output>
    <button type="button" :disabled="quantite >= 100" aria-label="Un de plus" @click="quantite++">+</button>
  </div>
</template>

<style scoped>
.quantite { display: inline-flex; align-items: center; }
button { width: 46px; height: 46px; border: 1px solid var(--contour); border-radius: 10px; background: #fff; color: inherit; font: 700 1.2rem/1 var(--police); cursor: pointer; }
button:disabled { opacity: 0.45; cursor: default; }
output { min-width: 44px; text-align: center; font-weight: 700; }
</style>
