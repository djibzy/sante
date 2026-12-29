<script setup lang="ts">
import type { Evenement } from '~/types/campagnes'

// Un webinaire, un exposé ou un live : son image, son genre, quand et où, qui parle, et si l'on
// peut encore s'inscrire. Toute la carte ouvre la fiche.
withDefaults(defineProps<{ evenement: Evenement; niveau?: 'h2' | 'h3' | 'h4'; dansCampagne?: boolean }>(), { niveau: 'h2' })
</script>

<template>
  <article class="carte evenement" :class="{ eteint: !aVenir(evenement) }">
    <div class="visuel">
      <ImageScene :scene="GENRES_EVENEMENT[evenement.genre].scene" :couleur="evenement.couleur" />
      <EtiquetteType :type="evenement.genre" :nom="evenement.libelle_genre" class="etiquette" />
    </div>
    <div class="corps">
      <component :is="niveau"><NuxtLink :to="`/evenements/${evenement.id}`">{{ evenement.titre }}</NuxtLink></component>
      <p v-if="!dansCampagne" class="campagne">{{ evenement.nom_campagne }}</p>
      <p>{{ jourLong(evenement.jour) }}<template v-if="evenement.heure_debut">, {{ heureCourte(evenement.heure_debut) }}</template></p>
      <p class="doux">{{ [evenement.intervenant, evenement.lieu].filter(Boolean).join(' · ') || 'En ligne' }}</p>
      <p class="etat" :class="{ ouvert: evenement.etat === 'ouvert' || (evenement.inscrit && aVenir(evenement)) }">{{ evenement.inscrit && aVenir(evenement) ? '✓ Vous êtes inscrit(e)' : etatEvenement(evenement) }}</p>
    </div>
  </article>
</template>

<style scoped>
.evenement { position: relative; display: flex; flex-direction: column; padding: 0; overflow: hidden; }
.evenement:hover { border-color: var(--primaire); }
.visuel { position: relative; }
.visuel .image-scene { aspect-ratio: 400 / 185; }
.eteint .image-scene { filter: grayscale(0.8); }
.visuel .etiquette { position: absolute; left: 10px; bottom: 10px; }
.corps { flex: 1; display: flex; flex-direction: column; gap: 2px; padding: 12px 14px; overflow-wrap: anywhere; }
.corps :is(h2, h3, h4) { margin: 0; font-family: var(--police-titres); font-size: 1.08rem; font-weight: 600; }
.corps a { color: inherit; text-decoration: none; }
.corps a::after { content: ''; position: absolute; inset: 0; }
.corps a:focus-visible { outline: 0; }
.evenement:has(a:focus-visible) { outline: 3px solid var(--accent); outline-offset: 2px; }
.corps p { margin: 0; font-size: 0.9rem; }
.corps .campagne { margin-bottom: 4px; color: var(--primaire-fonce); font-weight: 600; font-size: 0.85rem; }
.doux { color: var(--texte-doux); }
.corps .etat { margin-top: auto; padding-top: 8px; font-weight: 650; color: var(--texte-doux); }
.corps .etat.ouvert { color: var(--succes); }
</style>
