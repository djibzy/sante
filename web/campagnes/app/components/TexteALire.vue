<script setup lang="ts">
/** Un texte à lire avant un accord (notice, charte) : l'essentiel en clair, le texte entier d'un geste. */
withDefaults(defineProps<{ titre: string; niveau?: 'h2' | 'h3' }>(), { niveau: 'h3' })
</script>

<template>
  <details class="a-lire">
    <summary>
      <component :is="niveau" class="titre">{{ titre }}</component>
      <span class="geste" aria-hidden="true" />
      <span v-if="$slots.essentiel" class="essentiel"><slot name="essentiel" /></span>
    </summary>
    <div class="texte"><slot /></div>
  </details>
</template>

<style scoped>
.a-lire { margin: 0 0 8px; padding: 12px 14px; border-radius: 12px; background: var(--fond-doux); }
.a-lire summary { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 2px 12px; align-items: baseline; list-style: none; cursor: pointer; }
.a-lire summary::-webkit-details-marker { display: none; }
.titre { margin: 0; font-size: 1.05rem; }
.geste { color: var(--primaire-fonce); font-size: 0.88rem; font-weight: 700; text-decoration: underline; }
.geste::after { content: 'Lire'; }
.a-lire[open] .geste::after { content: 'Fermer'; }
.essentiel { grid-column: 1 / -1; color: var(--texte-doux); font-size: 0.84rem; }
.texte { margin-top: 10px; font-size: 0.92rem; }
.texte :deep(p) { margin: 0 0 6px; }
.texte :deep(ol) { margin: 0 0 6px; padding-left: 1.3em; display: grid; gap: 4px; }
</style>
