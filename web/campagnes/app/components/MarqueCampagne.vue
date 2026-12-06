<script setup lang="ts">
import type { IdentiteCampagne } from '~/types/campagnes'

// Une campagne telle qu'on la reconnaît : son logo, son nom, son slogan, sur sa couleur.
withDefaults(defineProps<{
  reference: string
  nom: string
  identite?: IdentiteCampagne | null
  /** Le niveau du titre : h2 dans une liste, h1 en tête de page. */
  niveau?: 'h1' | 'h2' | 'h3' | 'p'
  taille?: number
}>(), { identite: null, niveau: 'h2', taille: 44 })
</script>

<template>
  <div class="marque-campagne" :style="identite?.couleur ? { '--campagne': identite.couleur } : undefined">
    <LogoCampagne :reference="reference" :nom="nom" :identite="identite" :taille="taille" />
    <div class="textes">
      <component :is="niveau" class="nom">{{ nom }}</component>
      <p v-if="identite?.slogan" class="slogan">{{ identite.slogan }}</p>
      <slot />
    </div>
  </div>
</template>

<style scoped>
.marque-campagne {
  --campagne: var(--primaire);
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-left: 5px solid var(--campagne);
  border-radius: 10px;
  background: color-mix(in srgb, var(--campagne) 7%, var(--surface));
}
.textes { min-width: 0; }
.nom { margin: 0; font-size: 1.15rem; line-height: 1.25; }
.slogan { margin: 2px 0 0; color: var(--campagne); font-weight: 600; font-size: 0.95rem; }
</style>
