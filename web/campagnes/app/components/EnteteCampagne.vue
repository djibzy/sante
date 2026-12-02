<script setup lang="ts">
import type { Campagne } from '~/types/campagnes'

// Titre d'une campagne et ses onglets, selon le mode (terrain, digital) et mon rôle.
const props = defineProps<{ campagne: Campagne | null; reference: string; erreur?: string }>()
const { pilote } = useMoi()
const base = computed(() => `/campagnes/${props.reference}`)
const digital = computed(() => props.campagne?.mode !== 'physique')
const couleur = computed(() => ({
  'pastille-attente': props.campagne?.cycle === 'brouillon' || props.campagne?.cycle === 'archivee',
  'pastille-accent': props.campagne?.cycle === 'pret',
  'pastille-succes': props.campagne?.cycle === 'en_cours',
}))
</script>

<template>
  <div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p class="sur-titre"><NuxtLink to="/campagnes">Campagnes</NuxtLink> · {{ reference }}</p>
    <div class="entete-page">
      <h1>{{ campagne?.nom ?? 'Campagne' }}</h1>
      <span v-if="campagne" class="pastille" :class="couleur">{{ campagne.libelle_cycle }}</span>
    </div>
    <p v-if="campagne" class="rappel">
      {{ periode(campagne.debut_le, campagne.fin_le) }}<template v-if="campagne.commune"> · {{ campagne.commune }}</template>
      <template v-if="!campagne.ouverte"> · clôturée : plus de modification</template>
    </p>
    <p v-if="campagne?.nominatif_efface_le" class="alerte alerte-info" role="note">
      Fin de conservation : les missions, les relevés et les accès des bénévoles de cette campagne
      ont été effacés le {{ formaterDate(campagne.nominatif_efface_le) }}. Le bilan reste, figé à cette date.
    </p>
    <nav v-if="campagne" class="onglets" aria-label="Rubriques de la campagne">
      <NuxtLink :to="base" :class="{ actif: $route.path.toUpperCase() === base.toUpperCase() }">Vue d'ensemble</NuxtLink>
      <NuxtLink :to="`${base}/plan`" active-class="actif">Plan</NuxtLink>
      <!-- Une campagne digitale a aussi ses formations et ses directs : les activités et leurs
           missions sont de tous les modes. -->
      <NuxtLink :to="`${base}/activites`" active-class="actif">Activités</NuxtLink>
      <NuxtLink :to="`${base}/missions`" :class="{ actif: $route.path.toLowerCase().endsWith('/presences') }" active-class="actif">Missions</NuxtLink>
      <NuxtLink v-if="pilote" :to="`${base}/contenus`" active-class="actif">Contenus</NuxtLink>
      <NuxtLink v-if="digital" :to="`${base}/digital`" active-class="actif">Digital</NuxtLink>
      <NuxtLink v-if="pilote && digital" :to="`${base}/releves`" active-class="actif">Relevés</NuxtLink>
      <NuxtLink :to="`${base}/indicateurs`" active-class="actif">Indicateurs</NuxtLink>
      <NuxtLink v-if="pilote" :to="`${base}/moyens`" active-class="actif">Moyens</NuxtLink>
      <NuxtLink :to="`${base}/fichiers`" active-class="actif">Fichiers</NuxtLink>
      <NuxtLink v-if="pilote" :to="`${base}/signalements`" active-class="actif">Signalements</NuxtLink>
      <NuxtLink v-if="pilote" :to="`${base}/bilan`" active-class="actif">Bilan</NuxtLink>
    </nav>
  </div>
</template>
