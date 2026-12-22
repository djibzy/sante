<script setup lang="ts">
import type { Staff } from '~/types/formation'

// Le programme : ce que tout le groupe voit d'un staff.
defineProps<{ staffs: Staff[], vide: string }>()
const presente = (s: Staff) => s.exposants.map(e => `${e.nom} (${e.ecole}, ${e.filiere})`).join(' et ')
</script>

<template>
  <p v-if="!staffs.length" class="aide">{{ vide }}</p>
  <ul v-else class="liste">
    <li v-for="s in staffs" :key="s.id" class="carte">
      <span class="aide">{{ s.genre === 'exercice' ? 'Exercice proposé' : 'Exposé' }}<template v-if="s.prevu_le"> · {{ formaterDateHeure(s.prevu_le) }}</template></span>
      <strong>{{ s.sujet }}</strong>
      <span v-if="s.exposants.length">{{ presente(s) }}</span>
      <ol v-if="s.plan.length"><li v-for="p in s.plan" :key="p">{{ p }}</li></ol>
      <span v-if="s.motivation" class="aide">{{ s.motivation }}</span>
      <span v-if="s.support || s.serie_id" class="boutons">
        <a v-if="s.support" :href="s.support" target="_blank" rel="noopener" class="bouton bouton-discret">Ouvrir le support</a>
        <NuxtLink v-if="s.serie_id" :to="`/series/${s.serie_id}`" class="bouton bouton-secondaire">Refaire l'exercice</NuxtLink>
      </span>
    </li>
  </ul>
</template>

<style scoped>
.liste { list-style: none; margin: 0 0 16px; padding: 0; display: grid; gap: 10px; }
.liste > li { display: grid; gap: 4px; padding: 14px 16px; }
ol { margin: 0; padding-left: 1.3em; }
.boutons { margin-top: 4px; }
</style>
