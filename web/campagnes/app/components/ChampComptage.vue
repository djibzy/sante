<script setup lang="ts">
import type { Comptage } from '~/types/campagnes'

// Un comptage : un nombre d'au moins 5, ou la case « moins de 5 ». Un nombre de 0 à 4 pourrait
// désigner quelqu'un : il n'est jamais saisi tel quel. Vide : non mesuré.
const modele = defineModel<Comptage>({ default: null })
defineProps<{ identifiant: string; libelle: string; aide?: string }>()
const petit = computed(() => modele.value === PETIT)

function saisir(evenement: Event) {
  const texte = (evenement.target as HTMLInputElement).value
  modele.value = texte === '' ? null : Number(texte)
}
</script>

<template>
  <div class="champ">
    <label :for="identifiant">{{ libelle }}</label>
    <div class="comptage">
      <input
        :id="identifiant" type="number" inputmode="numeric" min="5" step="1" placeholder="5 ou plus"
        :value="typeof modele === 'number' ? modele : ''" :disabled="petit" @input="saisir"
      >
      <label class="petit">
        <input type="checkbox" :checked="petit" @change="modele = petit ? null : PETIT">
        moins de 5
      </label>
    </div>
    <span v-if="aide" class="aide">{{ aide }}</span>
  </div>
</template>

<style scoped>
.comptage { display: flex; gap: 10px; align-items: center; }
.comptage input[type=number] { flex: 1; }
.petit { display: inline-flex; align-items: center; gap: 6px; font-weight: 500; white-space: nowrap; min-height: 46px; }
.petit input { width: 20px; height: 20px; min-height: 0; padding: 0; accent-color: var(--primaire); }
</style>
