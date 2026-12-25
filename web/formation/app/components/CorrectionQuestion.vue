<script setup lang="ts">
import type { Correction } from '~/types/formation'

// Une question corrigée : chaque choix dit en toutes lettres s'il était bon et si on l'a coché
// (jamais la couleur seule), puis l'explication.
// « image » : celle du téléphone. « horsLigne » : ni son, ni fiche, faute de réseau.
defineProps<{ correction: Correction, image?: string, horsLigne?: boolean }>()
</script>

<template>
  <div class="correction">
    <p>
      <span class="pastille" :class="correction.correcte ? 'pastille-succes' : 'pastille-danger'">
        {{ correction.correcte ? 'Juste' : correction.hors_delai ? 'Temps écoulé' : correction.votre_choix.length ? 'Faux' : 'Sans réponse' }}
      </span>
    </p>
    <ContexteQuestion :question="correction" :image="image" />
    <h2>{{ correction.enonce }}</h2>
    <ul>
      <li v-for="(texte, i) in correction.choix" :key="i" :class="{ bonne: correction.bonnes.includes(i), ratee: correction.votre_choix.includes(i) && !correction.bonnes.includes(i) }">
        <span>{{ texte }}</span>
        <small>
          {{ [correction.bonnes.includes(i) ? 'Bonne réponse' : '', correction.votre_choix.includes(i) ? 'Votre choix' : ''].filter(Boolean).join(' · ') }}
        </small>
      </li>
    </ul>
    <p v-if="correction.explication" class="explication"><strong>Pourquoi ?</strong> {{ correction.explication }}</p>
    <template v-if="!horsLigne">
      <MediaFormation v-if="correction.audio_id" :id="correction.audio_id" genre="son" texte="Écouter l'explication en français" />
      <MediaFormation v-if="correction.audio_bambara_id" :id="correction.audio_bambara_id" genre="son" texte="Écouter l'explication en bambara" />
      <p v-if="correction.fiche"><NuxtLink :to="`/fiches/${correction.fiche.id}`">Lire la fiche de cours : {{ correction.fiche.titre }}</NuxtLink></p>
    </template>
  </div>
</template>

<style scoped>
.correction p { margin: 0 0 8px; }
.correction h2 { margin: 0 0 10px; font-size: 1.15rem; }
ul { list-style: none; margin: 0 0 10px; padding: 0; display: grid; gap: 6px; }
li { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 2px 12px; padding: 10px 12px; border: 1.5px solid var(--bordure); border-radius: 10px; }
li small { font-weight: 650; }
.bonne { background: var(--succes-clair); border-color: var(--succes); color: var(--primaire-fonce); }
.ratee { background: var(--danger-clair); border-color: var(--danger); color: var(--danger); }
.explication { padding: 10px 12px; background: var(--fond-doux); border-radius: 10px; white-space: pre-line; }
</style>
