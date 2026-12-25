<script setup lang="ts">
import type { Formation } from '~/types/professionnels'

const props = defineProps<{ formation: Formation }>()
const debut = computed(() => props.formation.debut_le && jourEtMois(props.formation.debut_le))
</script>

<template>
  <article class="ligne" :class="{ finie: formation.etat === 'termine' }">
    <p v-if="debut" class="date"><span class="chiffre">{{ debut.jour }}</span> {{ debut.mois }}</p>
    <p v-else class="date date-inconnue">Date à venir</p>
    <div>
      <h3><NuxtLink :to="`/formations/${formation.id}`">{{ formation.titre }}</NuxtLink></h3>
      <p>{{ formation.structure }}, {{ ouSuivre(formation) }}</p>
      <p class="aide">{{ nomTheme(formation.theme) }} · {{ pourQui(formation) }}</p>
    </div>
    <div class="cote">
      <EtatFormation :etat="formation.etat" />
      <span v-if="formation.mise_en_avant" class="payee">Annonce payée</span>
      <strong v-if="nomCout(formation.cout_fcfa)">{{ nomCout(formation.cout_fcfa) }}</strong>
      <span v-if="precision(formation)" class="aide">{{ precision(formation) }}</span>
    </div>
  </article>
</template>

<style scoped>
.ligne { display: grid; grid-template-columns: 64px minmax(0, 1fr); gap: 8px 16px; padding: 22px 0; border-top: 1.5px solid #d8ccb8; }
.ligne p { margin: 0; overflow-wrap: anywhere; }
.date { text-align: center; color: var(--primaire-fonce); font-weight: 650; }
.date .chiffre { display: block; font-size: 2.1rem; line-height: 1; }
.date-inconnue { font-size: 0.9rem; line-height: 1.25; }
.finie .date { color: var(--texte-doux); }
h3 { margin: 0 0 4px; font-size: 1.3rem; line-height: 1.2; overflow-wrap: anywhere; }
h3 a { color: var(--texte); text-decoration-color: #c9b896; text-underline-offset: 4px; }
h3 a:hover { color: var(--primaire-fonce); }
.cote { grid-column: 2; display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; }
.payee { padding: 2px 10px; border: 1.5px solid var(--texte-doux); border-radius: 999px; font-size: 0.85rem; font-weight: 650; }
.cote strong { font-size: 1.1rem; }
@media (min-width: 760px) {
  .ligne { grid-template-columns: 92px minmax(0, 1fr) 250px; gap: 8px 28px; padding: 26px 0; }
  .date .chiffre { font-size: 2.9rem; }
  h3 { font-size: 1.5rem; }
  .cote { grid-column: auto; flex-direction: column; align-items: flex-end; text-align: right; }
}
</style>
