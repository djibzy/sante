<script setup lang="ts">
import type { Boutique } from '~/types/marche'

// Ce qui aide à choisir une boutique : vérifiée, ouverte en ce moment, notée par ses clients.
defineProps<{ boutique: Pick<Boutique, 'est_verifiee' | 'ouverte_maintenant' | 'note' | 'notes_nombre'> }>()
</script>

<template>
  <span class="infos">
    <BoutiqueVerifiee v-if="boutique.est_verifiee" />
    <span v-if="boutique.ouverte_maintenant !== null" class="pastille" :class="boutique.ouverte_maintenant ? 'pastille-succes' : 'pastille-attente'">{{ boutique.ouverte_maintenant ? 'Ouvert' : 'Fermé' }}</span>
    <span v-if="boutique.note !== null" class="note"><Picto nom="etoile" :taille="16" /> {{ formaterNote(boutique.note) }}<span class="visuellement-cache"> sur 5</span> ({{ boutique.notes_nombre }} avis)</span>
  </span>
</template>

<style scoped>
.infos { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.infos:empty { display: none; }
.note { display: inline-flex; align-items: center; gap: 4px; font-size: 0.92rem; font-weight: 600; }
.note :deep(path) { fill: var(--jaune); }
</style>
