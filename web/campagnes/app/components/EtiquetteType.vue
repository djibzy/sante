<script setup lang="ts">
import type { GenreEvenement, TypeMission } from '~/types/campagnes'

// Le type d'une mission, ou le genre d'un événement : toujours la même couleur et le même dessin, partout.
const props = defineProps<{ type: TypeMission | GenreEvenement; nom: string; nombre?: number; clair?: boolean }>()
const t = computed(() => ({ ...TYPES_MISSION, ...GENRES_EVENEMENT })[props.type])
</script>

<template>
  <span class="type" :class="{ clair }" :style="{ '--type': t.couleur }">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="t.trace" /></svg>
    <template v-if="nombre !== undefined">{{ nombre }}&nbsp;</template>{{ nom }}
  </span>
</template>

<style scoped>
.type { display: inline-flex; align-items: center; gap: 0; padding: 3px 10px 3px 7px; border-radius: 999px; background: var(--type); color: #fff; font-size: 0.78rem; font-weight: 650; white-space: nowrap; }
.type svg { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; margin-right: 5px; }
.clair { background: transparent; color: var(--type); box-shadow: inset 0 0 0 1.5px currentColor; }
</style>
