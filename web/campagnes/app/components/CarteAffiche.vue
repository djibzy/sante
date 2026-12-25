<script setup lang="ts">
import type { Affiche } from '~/types/campagnes'

// Une publication ou une publicité, sur la page d'accueil. Une publicité le dit toujours.
defineProps<{ affiche: Affiche }>()
</script>

<template>
  <article class="carte affiche">
    <ImageAffiche :affiche="affiche" />
    <div class="corps">
      <p v-if="affiche.genre === 'publicite'" class="genre">Publicité</p>
      <h3>{{ affiche.titre }}</h3>
      <p v-if="affiche.texte" class="texte">{{ affiche.texte }}</p>
      <LienAffiche v-if="affiche.lien" :affiche="affiche" class="lien" />
    </div>
  </article>
</template>

<style scoped>
.affiche { display: flex; flex-direction: column; padding: 0; overflow: hidden; }
.affiche .image-affiche { width: 100%; aspect-ratio: 16 / 9; object-fit: cover; }
.corps { flex: 1; display: flex; flex-direction: column; align-items: flex-start; gap: 4px; padding: 14px 16px; overflow-wrap: anywhere; }
.corps h3 { margin: 0; font-size: 1.12rem; }
.corps p { margin: 0; }
.texte { font-size: 0.93rem; white-space: pre-line; }
.corps .genre { padding: 1px 8px; border-radius: 6px; background: var(--sable); font-size: 0.76rem; font-weight: 650; }
.lien { display: inline-flex; align-items: center; min-height: 44px; margin-top: auto; font-weight: 650; }
</style>
