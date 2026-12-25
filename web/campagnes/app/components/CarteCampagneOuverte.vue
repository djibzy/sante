<script setup lang="ts">
import type { CampagneCatalogue } from '~/types/campagnes'

// Une campagne dans le catalogue : son image à sa couleur, qui la porte, où et quand, et combien de
// missions de chaque type elle propose.
withDefaults(defineProps<{ campagne: CampagneCatalogue; niveau?: 'h2' | 'h3' }>(), { niveau: 'h2' })
</script>

<template>
  <article class="carte campagne">
    <div class="visuel">
      <ImageScene :scene="sceneDeCampagne(campagne.mode)" :couleur="campagne.couleur" />
      <span class="pastille" :class="campagne.etat === 'en_cours' ? 'pastille-succes' : 'pastille-accent'">{{ etatCampagne(campagne) }}</span>
    </div>
    <div class="corps">
      <component :is="niveau"><NuxtLink :to="`/decouvrir/${campagne.reference}`">{{ campagne.nom }}</NuxtLink></component>
      <p v-if="campagne.theme">{{ campagne.theme }}</p>
      <p class="doux">{{ campagne.organisateur }}<template v-if="campagne.commune"> · {{ campagne.commune }}</template></p>
      <p class="doux">{{ periode(campagne.debut_le, campagne.fin_le) }}</p>
      <div v-if="campagne.types.length" class="types">
        <EtiquetteType v-for="t in campagne.types" :key="t.type" :type="t.type" :nom="t.libelle_type" :nombre="t.nombre" clair />
      </div>
      <p class="etat" :class="{ ouverte: campagne.rejointe || campagne.missions_ouvertes }">
        <template v-if="campagne.rejointe">✓ Vous y participez</template>
        <template v-else-if="campagne.missions_ouvertes">{{ campagne.missions_ouvertes }} mission{{ campagne.missions_ouvertes > 1 ? 's' : '' }} à prendre</template>
        <template v-else>{{ campagne.missions ? 'Inscriptions bientôt' : 'Missions bientôt' }}</template>
      </p>
    </div>
  </article>
</template>

<style scoped>
.campagne { position: relative; display: flex; flex-direction: column; padding: 0; overflow: hidden; }
.campagne:hover { border-color: var(--primaire); }
.visuel { position: relative; }
.visuel .image-scene { aspect-ratio: 400 / 185; }
.visuel .pastille { position: absolute; right: 10px; top: 10px; }
.corps { flex: 1; display: flex; flex-direction: column; gap: 2px; padding: 12px 14px; overflow-wrap: anywhere; }
.corps :is(h2, h3) { margin: 0; font-size: 1.15rem; }
.corps a { color: inherit; text-decoration: none; }
.corps a::after { content: ''; position: absolute; inset: 0; }
.corps a:focus-visible { outline: 0; }
.campagne:has(a:focus-visible) { outline: 3px solid var(--accent); outline-offset: 2px; }
.corps p { margin: 0; font-size: 0.9rem; }
.doux { color: var(--texte-doux); }
.types { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 8px; }
.corps .etat { margin-top: auto; padding-top: 10px; font-weight: 650; color: var(--texte-doux); }
.corps .etat.ouverte { color: var(--succes); }
</style>
