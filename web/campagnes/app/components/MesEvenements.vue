<script setup lang="ts">
import type { Evenement } from '~/types/campagnes'

// Les événements où je suis inscrit, avec le lien pour rejoindre le jour venu. Rien sinon.
defineProps<{ evenements: Evenement[] }>()
</script>

<template>
  <section v-if="evenements.length" class="carte miens" aria-labelledby="t-miens">
    <h2 id="t-miens">Mes événements</h2>
    <ul>
      <li v-for="e in evenements" :key="e.id">
        <span><NuxtLink :to="`/evenements/${e.id}`">{{ e.titre }}</NuxtLink><span class="aide">{{ e.libelle_genre }} · {{ jourLong(e.jour) }}<template v-if="e.heure_debut">, {{ heureCourte(e.heure_debut) }}</template></span></span>
        <span v-if="e.etat === 'annule'" class="pastille pastille-danger">Annulé</span>
        <a v-else-if="e.lien && e.jour === aujourdHui()" :href="e.lien" target="_blank" rel="noopener noreferrer" class="bouton bouton-petit" :aria-label="`Rejoindre « ${e.titre} »`">Rejoindre</a>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.miens { margin: 0 0 18px; padding: 12px 16px; }
.miens h2 { margin: 0; font-size: 1.12rem; }
.miens ul { margin: 0; padding: 0; list-style: none; }
.miens li { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 8px 0; }
.miens li + li { border-top: 1px solid var(--bordure); }
.miens li > span:first-child { display: grid; min-width: 0; overflow-wrap: anywhere; }
.miens a:not(.bouton) { font-weight: 650; }
</style>
