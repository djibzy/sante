<script setup lang="ts">
import type { CampagneResume } from '~/types/campagnes'

// Une campagne dans une liste : son image à sa couleur, son logo, son état, ses dates.
withDefaults(defineProps<{ campagne: CampagneResume; niveau?: 'h2' | 'h3' }>(), { niveau: 'h2' })
</script>

<template>
  <NuxtLink :to="`/campagnes/${campagne.reference}`" class="carte carte-campagne">
    <div class="visuel">
      <ImageScene :scene="sceneDeCampagne(campagne.mode)" :couleur="campagne.identite?.couleur" />
      <span class="pastille" :class="{ 'pastille-succes': campagne.cycle === 'en_cours', 'pastille-accent': campagne.cycle === 'pret', 'pastille-attente': !['en_cours', 'pret'].includes(campagne.cycle) }">{{ campagne.libelle_cycle }}</span>
    </div>
    <div class="corps">
      <LogoCampagne :reference="campagne.reference" :nom="campagne.nom" :identite="campagne.identite" :version="campagne.revision" :taille="48" />
      <div class="textes">
        <component :is="niveau">{{ campagne.nom }}</component>
        <p v-if="campagne.theme">{{ campagne.theme }}</p>
        <p class="aide">
          {{ periode(campagne.debut_le, campagne.fin_le) }}<template v-if="campagne.commune"> · {{ campagne.commune }}</template> ·
          {{ campagne.mode === 'mixte' ? 'terrain et digital' : campagne.mode === 'physique' ? 'terrain' : 'digital' }} · {{ campagne.reference }}
        </p>
      </div>
    </div>
  </NuxtLink>
</template>

<style scoped>
.carte-campagne { display: block; padding: 0; overflow: hidden; color: var(--texte); text-decoration: none; }
.carte-campagne:hover { border-color: var(--primaire); }
.visuel { position: relative; }
.visuel .image-scene { aspect-ratio: 400 / 180; }
.visuel .pastille { position: absolute; right: 12px; top: 12px; }
.corps { display: flex; gap: 12px; align-items: flex-start; padding: 14px 16px 16px; }
.corps .logo-campagne { margin-top: -34px; position: relative; border: 3px solid var(--surface); box-sizing: content-box; }
.textes { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.textes h2, .textes h3 { margin: 0 0 2px; font-size: 1.2rem; }
.textes p { margin: 0; }
</style>
