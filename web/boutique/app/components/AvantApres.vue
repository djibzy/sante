<script setup lang="ts">
// Avant / après la broderie : deux photos superposées ; le curseur découvre l'une ou l'autre
// (au doigt, à la souris ou au clavier). Les photos viennent de la gestion (Vitrine).
defineProps<{ avant: string, apres: string }>()
const adresse = useAdresseImage()
const part = ref(50)
</script>

<template>
  <figure class="avant-apres">
    <div class="cadre">
      <img :src="adresse(apres)" alt="Après : la blouse brodée" class="dessous" loading="lazy">
      <img :src="adresse(avant)" alt="Avant : la blouse sans broderie" class="dessus" :style="{ clipPath: `inset(0 ${100 - part}% 0 0)` }" loading="lazy">
      <span class="trait" :style="{ left: `${part}%` }" aria-hidden="true" />
      <span class="etiquette gauche" aria-hidden="true">Avant</span>
      <span class="etiquette droite" aria-hidden="true">Après</span>
    </div>
    <label class="curseur">
      <span class="visuellement-cache">Comparer avant et après la broderie</span>
      <input v-model.number="part" type="range" min="0" max="100" step="1">
    </label>
    <figcaption class="aide">Faites glisser pour comparer la blouse avant et après la broderie.</figcaption>
  </figure>
</template>

<style scoped>
.avant-apres { margin: 0; display: grid; gap: 8px; max-width: 560px; }
.cadre { position: relative; aspect-ratio: 4 / 5; border-radius: var(--rayon); overflow: hidden; background: var(--fond-doux); }
.cadre img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.trait { position: absolute; top: 0; bottom: 0; width: 3px; margin-left: -1.5px; background: #fff; box-shadow: 0 0 0 1px rgb(0 0 0 / 0.25); }
.etiquette { position: absolute; top: 10px; padding: 3px 10px; border-radius: 999px; background: rgb(255 255 255 / 0.92); color: var(--texte); font-weight: 700; font-size: 0.85rem; }
.etiquette.gauche { left: 10px; }
.etiquette.droite { right: 10px; }
.curseur input { width: 100%; min-height: 32px; accent-color: var(--primaire); }
</style>
