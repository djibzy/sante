<script setup lang="ts">
import type { CouleurFil, Ecriture } from '~/utils/broderie'

// La couleur du fil et l'écriture, avec le nom tel qu'il sera brodé sur le tissu choisi. Rien de
// choisi : l'atelier prend le fil qui se lit le mieux et l'écriture classique.
const props = defineProps<{ prefixe: string, texte: string, tissu?: string | null }>()
const fil = defineModel<CouleurFil | null>('fil', { default: null })
const ecriture = defineModel<Ecriture | null>('ecriture', { default: null })
const peuVisible = computed(() => filPeuVisible(fil.value, props.tissu ?? null))
</script>

<template>
  <div class="fil-et-ecriture">
    <div class="choix-fil" role="radiogroup" aria-label="Couleur du fil">
      <span class="etiquette" aria-hidden="true">Fil</span>
      <label class="option-fil" :class="{ actif: !fil }">
        <input v-model="fil" type="radio" :name="`${prefixe}-fil`" :value="null" class="visuellement-cache">L'atelier choisit
      </label>
      <label v-for="f in FILS" :key="f.code" class="bobine" :class="{ actif: fil === f.code }" :title="f.nom">
        <input v-model="fil" type="radio" :name="`${prefixe}-fil`" :value="f.code" class="visuellement-cache">
        <span class="teinte-fil" :style="{ background: f.hex }" aria-hidden="true" /><span class="visuellement-cache">{{ f.nom }}</span>
      </label>
    </div>
    <div class="choix-fil" role="radiogroup" aria-label="Écriture">
      <span class="etiquette" aria-hidden="true">Écriture</span>
      <label v-for="e in ECRITURES" :key="e.code" class="option-fil" :class="[`ecriture-${e.code}`, { actif: (ecriture ?? 'classique') === e.code }]">
        <input type="radio" :name="`${prefixe}-ecriture`" :checked="(ecriture ?? 'classique') === e.code" class="visuellement-cache" @change="ecriture = e.code">{{ e.nom }}
      </label>
    </div>
    <p class="apercu-brode"><EtiquetteBrodee :texte="texte" :tissu="tissu" :fil="fil" :ecriture="ecriture" /></p>
    <p v-if="peuVisible" class="aide" role="status">Ce fil se verra peu sur ce tissu : choisissez-en un plus clair ou plus foncé pour que votre nom se lise.</p>
  </div>
</template>

<style scoped>
.fil-et-ecriture { display: grid; gap: 8px; }
.fil-et-ecriture p { margin: 0; }
.choix-fil { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.etiquette { min-width: 4.4em; font-size: 0.92rem; font-weight: 650; }
.option-fil {
  display: inline-flex; align-items: center; min-height: 42px; padding: 0 14px; border: 1.5px solid var(--bordure);
  border-radius: 999px; background: var(--surface); cursor: pointer; font-size: 0.95rem;
}
.option-fil.actif { border-color: var(--primaire); background: var(--primaire-clair); color: var(--primaire-fonce); }
.bobine { display: grid; place-items: center; width: 42px; height: 42px; border: 2px solid transparent; border-radius: 50%; cursor: pointer; }
.bobine.actif { border-color: var(--primaire); }
.option-fil:focus-within, .bobine:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
.teinte-fil { width: 30px; height: 30px; border-radius: 50%; box-shadow: inset 0 0 0 1px rgb(23 21 58 / 30%); }
</style>
