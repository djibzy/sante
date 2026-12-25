<script setup lang="ts">
import type { MissionCatalogue } from '~/types/campagnes'

// Une mission dans le catalogue : son image, son type, son titre, sa campagne, quand et où, et si
// l'on peut encore s'inscrire. Toute la carte ouvre la fiche. `dansCampagne` : la page dit déjà la
// campagne et le type.
withDefaults(defineProps<{ mission: MissionCatalogue; niveau?: 'h2' | 'h3' | 'h4'; dansCampagne?: boolean }>(), { niveau: 'h2' })
</script>

<template>
  <article class="carte mission" :class="{ passee: mission.etat === 'passee' }">
    <div class="visuel">
      <ImageScene :scene="sceneDeMission(mission.titre, mission.libelle_type)" :couleur="mission.couleur" />
      <EtiquetteType v-if="!dansCampagne" :type="mission.type" :nom="mission.libelle_type" class="etiquette" />
    </div>
    <div class="corps">
      <component :is="niveau"><NuxtLink :to="`/missions/${mission.id}`">{{ mission.titre }}</NuxtLink></component>
      <p v-if="!dansCampagne" class="campagne">{{ mission.nom_campagne }}</p>
      <p>{{ quandMission(mission) }}<template v-if="mission.heure_debut">, {{ heureCourte(mission.heure_debut) }}</template></p>
      <p class="doux">{{ ouMission(mission) }}</p>
      <p class="etat" :class="mission.inscrit ? 'inscrit' : mission.etat">
        <template v-if="mission.inscrit">✓ Inscription confirmée</template>
        <template v-else-if="mission.proposition === 'en_attente'">Votre proposition attend une réponse</template>
        <template v-else-if="mission.proposition === 'acceptee'">✓ Vous y prenez part</template>
        <template v-else>{{ etatMission(mission) }}</template>
      </p>
    </div>
  </article>
</template>

<style scoped>
.mission { position: relative; display: flex; flex-direction: column; padding: 0; overflow: hidden; }
.mission:hover { border-color: var(--primaire); }
.visuel { position: relative; }
.visuel .image-scene { aspect-ratio: 400 / 185; }
.passee .image-scene { filter: grayscale(0.8); }
.visuel .etiquette { position: absolute; left: 10px; bottom: 10px; }
.corps { flex: 1; display: flex; flex-direction: column; gap: 2px; padding: 12px 14px; overflow-wrap: anywhere; }
.corps :is(h2, h3, h4) { margin: 0; font-family: var(--police-titres); font-size: 1.08rem; font-weight: 600; }
.corps a { color: inherit; text-decoration: none; }
.corps a::after { content: ''; position: absolute; inset: 0; }
.corps a:focus-visible { outline: 0; }
.mission:has(a:focus-visible) { outline: 3px solid var(--accent); outline-offset: 2px; }
.corps p { margin: 0; font-size: 0.9rem; }
.corps .campagne { margin-bottom: 4px; color: var(--primaire-fonce); font-weight: 600; font-size: 0.85rem; }
.doux { color: var(--texte-doux); }
.corps .etat { margin-top: auto; padding-top: 8px; font-weight: 650; color: var(--texte-doux); }
.corps .etat.ouverte, .corps .etat.inscrit { color: var(--succes); }
</style>
