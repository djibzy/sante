<script setup lang="ts">
import type { EtatFormation } from '~/types/professionnels'

defineProps<{ etat: EtatFormation }>()
</script>

<template>
  <span class="etat" :class="etat">{{ ETATS_FORMATION[etat] }}</span>
</template>

<style scoped>
.etat { display: inline-block; padding: 4px 12px; border-radius: 999px; background: var(--sable); color: #574d44; font-size: 0.88rem; font-weight: 700; white-space: nowrap; }
.ouvert { background: var(--primaire); color: #fff; }
.bientot { background: #f6dfae; color: var(--banco); }
.en_cours { background: var(--surface); color: var(--primaire-fonce); box-shadow: inset 0 0 0 1.5px var(--primaire); }
</style>
