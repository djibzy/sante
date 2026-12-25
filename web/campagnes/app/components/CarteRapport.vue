<script setup lang="ts">
import type { RapportPublic } from '~/types/campagnes'

// Le rapport d'une campagne : son titre, la campagne, et ses deux premiers chiffres.
withDefaults(defineProps<{ rapport: RapportPublic; niveau?: 'h2' | 'h3' }>(), { niveau: 'h2' })
</script>

<template>
  <article class="carte rapport">
    <ImageScene scene="equipe" :couleur="rapport.couleur" />
    <div class="corps">
      <component :is="niveau"><NuxtLink :to="`/rapports/${rapport.campagne}`">{{ rapport.titre }}</NuxtLink></component>
      <p class="campagne">{{ rapport.nom_campagne }}</p>
      <p v-for="c in rapport.chiffres.slice(0, 2)" :key="c.libelle">{{ c.libelle }} : <strong>{{ c.valeur }}</strong></p>
      <p class="doux">{{ rapport.organisateur }} · {{ jourLong(rapport.publie_le) }}</p>
    </div>
  </article>
</template>

<style scoped>
.rapport { position: relative; display: flex; flex-direction: column; padding: 0; overflow: hidden; }
.rapport:hover { border-color: var(--primaire); }
.rapport .image-scene { aspect-ratio: 400 / 160; }
.corps { flex: 1; display: flex; flex-direction: column; gap: 2px; padding: 12px 14px; overflow-wrap: anywhere; }
.corps :is(h2, h3) { margin: 0; font-size: 1.08rem; }
.corps a { color: inherit; text-decoration: none; }
.corps a::after { content: ''; position: absolute; inset: 0; }
.corps a:focus-visible { outline: 0; }
.rapport:has(a:focus-visible) { outline: 3px solid var(--accent); outline-offset: 2px; }
.corps p { margin: 0; font-size: 0.9rem; }
.corps .campagne { margin-bottom: 4px; color: var(--primaire-fonce); font-weight: 600; font-size: 0.85rem; }
.corps .doux { margin-top: auto; padding-top: 8px; color: var(--texte-doux); font-size: 0.85rem; }
</style>
