<script setup lang="ts">
import type { Proposition } from '~/types/campagnes'

// Ce qu'une structure a proposé, lu par elle-même ou par l'équipe.
defineProps<{ proposition: Proposition; equipe?: boolean }>()
</script>

<template>
  <div class="proposition">
    <header>
      <h2>{{ proposition.mission?.titre ?? proposition.nom }}</h2>
      <span class="pastille" :class="{ 'pastille-succes': proposition.statut === 'acceptee', 'pastille-attente': proposition.statut !== 'acceptee' }">{{ proposition.libelle_statut }}</span>
    </header>
    <p v-if="equipe"><strong>{{ proposition.structure }}</strong> {{ proposition.genre === 'campagne' ? 'propose cette campagne.' : 'veut prendre part à cette mission.' }}</p>
    <template v-if="proposition.mission">
      <p class="aide">{{ proposition.nom_campagne }} · {{ jourLong(proposition.mission.jour) }}<template v-if="proposition.mission.lieu"> · {{ proposition.mission.lieu }}</template></p>
    </template>
    <template v-else>
      <p>{{ proposition.objectif }}</p>
      <p class="aide">{{ [proposition.theme, proposition.public, proposition.commune, periode(proposition.debut_le, proposition.fin_le)].filter(Boolean).join(' · ') }}</p>
    </template>
    <p>{{ proposition.libelle_apport }}<template v-if="proposition.apport"> : {{ proposition.apport }}</template></p>
    <p v-if="proposition.reponse">Réponse : « {{ proposition.reponse }} »</p>
  </div>
</template>

<style scoped>
.proposition { display: grid; gap: 4px; overflow-wrap: anywhere; }
.proposition p { margin: 0; }
header { display: flex; gap: 10px; align-items: flex-start; justify-content: space-between; }
h2 { margin: 0; font-size: 1.08rem; }
</style>
