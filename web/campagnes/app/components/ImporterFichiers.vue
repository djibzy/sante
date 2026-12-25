<script setup lang="ts">
/**
 * Importer des fichiers ou tout un dossier : deux grands gestes clairs, et une seule petite ligne
 * pour dire ce qui est accepté. L'événement du champ remonte tel quel ; le champ est ensuite vidé,
 * pour pouvoir reprendre le même fichier.
 */
defineProps<{ accepte: string; desactive?: boolean }>()
const emit = defineEmits<{ choisir: [evenement: Event] }>()

function transmettre(evenement: Event) {
  emit('choisir', evenement)
  ;(evenement.target as HTMLInputElement).value = ''
}
</script>

<template>
  <div class="importer">
    <div class="sources">
      <label class="source" :class="{ inactive: desactive }">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 3h7l5 5v13H7zM14 3v5h5M13 18v-6M10 14.5l3-3 3 3" /></svg>
        <span>Importer des fichiers</span>
        <input type="file" multiple :accept="accepte" :disabled="desactive" @change="transmettre">
      </label>
      <label class="source" :class="{ inactive: desactive }">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h6l2 2h10v12H3zM12 17v-6M9 13.5l3-3 3 3" /></svg>
        <span>Importer un dossier</span>
        <input type="file" webkitdirectory multiple :disabled="desactive" @change="transmettre">
      </label>
    </div>
    <p class="mini"><slot /></p>
  </div>
</template>

<style scoped>
.importer { display: grid; gap: 6px; }
.sources { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.source { position: relative; display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 4px 10px; min-height: 64px; padding: 10px 12px; border: 1.5px solid var(--primaire); border-radius: 14px; background: var(--surface); color: var(--primaire-fonce); font-weight: 700; line-height: 1.2; text-align: center; cursor: pointer; }
.source:hover { background: var(--primaire-clair); }
.source:focus-within { outline: 3px solid var(--primaire); outline-offset: 2px; }
.source.inactive { opacity: 0.6; cursor: default; }
.source svg { width: 26px; height: 26px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
.source input { position: absolute; width: 1px; height: 1px; opacity: 0; }
.mini { margin: 0; color: var(--texte-doux); font-size: 0.8rem; }
</style>
