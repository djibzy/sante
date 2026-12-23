<script setup lang="ts">
import type { Genre } from '~/utils/mannequin'

// Femme ou homme : le mannequin change sur toutes les pages, et le choix est gardé.
const { genre, choisir } = useGenre()
const nom = useId()
const CHOIX: { valeur: Genre, libelle: string }[] = [{ valeur: 'femme', libelle: 'Femme' }, { valeur: 'homme', libelle: 'Homme' }]
</script>

<template>
  <div class="choix-genre" role="radiogroup" aria-label="Mannequin">
    <label v-for="c in CHOIX" :key="c.valeur" :class="{ actif: genre === c.valeur }">
      <input type="radio" :name="nom" :value="c.valeur" :checked="genre === c.valeur" class="visuellement-cache" @change="choisir(c.valeur)">
      {{ c.libelle }}
    </label>
  </div>
</template>

<style scoped>
.choix-genre { position: relative; display: inline-flex; padding: 3px; gap: 2px; border-radius: 999px; background: var(--surface); box-shadow: 0 1px 6px rgba(23, 21, 58, 0.16); }
.choix-genre label { display: grid; place-items: center; min-height: 38px; padding: 0 14px; border-radius: 999px; font-size: 0.88rem; font-weight: 650; cursor: pointer; }
.choix-genre .actif { background: var(--primaire); color: #fff; }
.choix-genre label:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
</style>
