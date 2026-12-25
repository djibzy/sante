<script setup lang="ts">
import type { Campagne } from '~/types/campagnes'

// Le cadrage, à lire : objectif, public, lieux, canaux.
defineProps<{ campagne: Campagne }>()
const { pilote } = useMoi()
</script>

<template>
  <dl class="definitions">
    <div v-if="campagne.theme"><dt>Thème</dt><dd>{{ campagne.theme }}</dd></div>
    <div><dt>Mode</dt><dd>{{ campagne.mode === 'mixte' ? 'Terrain et digital' : campagne.mode === 'physique' ? 'Terrain' : 'Digital' }}</dd></div>
    <div><dt>Objectif</dt><dd>{{ campagne.objectif || 'À préciser' }}</dd></div>
    <div><dt>Changement attendu</dt><dd>{{ campagne.changement || 'À préciser' }}</dd></div>
    <div><dt>Public visé</dt><dd>{{ campagne.public || 'À préciser' }}<template v-if="campagne.taille_audience"> (environ {{ nombre(campagne.taille_audience) }})</template></dd></div>
    <div v-if="campagne.mode !== 'digitale'"><dt>Lieux de terrain</dt><dd>{{ campagne.lieux || 'À préciser' }}</dd></div>
    <div v-if="campagne.mode !== 'physique'"><dt>Canaux</dt><dd>{{ campagne.canaux.join(', ') || 'À préciser' }}</dd></div>
    <div v-if="campagne.langues"><dt>Langues</dt><dd>{{ campagne.langues }}</dd></div>
    <div v-if="campagne.constat"><dt>Situation de départ</dt><dd>{{ campagne.constat }}<template v-if="campagne.sources_constat"> ({{ campagne.sources_constat }})</template></dd></div>
    <div v-if="campagne.structure"><dt>Structure</dt><dd>{{ campagne.structure.nom }}</dd></div>
    <div><dt>Relecture par un professionnel</dt><dd>{{ campagne.relecture_clinique_requise ? 'Exigée' : 'Non exigée' }}</dd></div>
    <div v-if="campagne.conservation_jusqu_au"><dt>Données nominatives modifiables jusqu'au</dt><dd>{{ formaterDate(campagne.conservation_jusqu_au) }}</dd></div>
    <div v-if="pilote"><dt>Espace partenaire</dt><dd>{{ campagne.portail_partenaire ? 'Ouvert' : 'Fermé' }}<template v-if="campagne.objectif_partenaire"> · {{ campagne.objectif_partenaire }}</template></dd></div>
  </dl>
</template>
