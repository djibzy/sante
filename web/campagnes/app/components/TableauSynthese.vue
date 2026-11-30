<script setup lang="ts">
import type { LigneSynthese } from '~/types/campagnes'

// Par réseau, format et compteur : la cible, ce qui est déclaré, ce qui est relu. Un total n'est
// donné exact que si aucune part n'est « moins de 5 » ; sinon « au moins N ».
const props = defineProps<{ lignes: LigneSynthese[]; legende: string }>()
const utiles = computed(() => props.lignes.filter(
  l => l.cible !== null || l.declare.parts > l.declare.non_mesures || l.relu.parts > l.relu.non_mesures,
))
</script>

<template>
  <p v-if="!utiles.length" class="aide">Aucun relevé déclaré et aucune cible fixée pour le moment.</p>
  <div v-else class="tableau-defilant" tabindex="0" role="region" :aria-label="legende">
    <table class="tableau">
      <caption class="visuellement-cache">{{ legende }}</caption>
      <thead>
        <tr>
          <th scope="col">Réseau et format</th>
          <th scope="col">Compteur</th>
          <th scope="col" class="nombre">Cible</th>
          <th scope="col" class="nombre">Déclaré</th>
          <th scope="col" class="nombre">Relu</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="l in utiles" :key="`${l.reseau}-${l.format}-${l.mesure}`">
          <th scope="row">{{ l.nom_reseau }} · {{ l.nom_format }}</th>
          <td>{{ l.libelle }}</td>
          <td class="nombre">
            <template v-if="l.cible !== null">{{ nombre(l.cible) }}<small v-if="l.source_cible === 'hypothese'"> (hypothèse)</small></template>
            <template v-else>–</template>
          </td>
          <td class="nombre">
            {{ lireCumul(l.declare) }}
            <small v-if="reserveCumul(l.declare)" class="reserve">{{ reserveCumul(l.declare) }}</small>
          </td>
          <td class="nombre">
            {{ lireCumul(l.relu) }}
            <small v-if="reserveCumul(l.relu)" class="reserve">{{ reserveCumul(l.relu) }}</small>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
th[scope=row] { font-weight: 600; }
small { color: var(--texte-doux); font-weight: 400; }
.reserve { display: block; white-space: normal; max-width: 24ch; margin-left: auto; }
</style>
