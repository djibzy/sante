<script setup lang="ts">
// Pictogrammes au trait ; toujours à côté d'un texte ou d'un nom accessible.
withDefaults(defineProps<{ nom: keyof typeof TRACES, taille?: number }>(), { taille: 20 })
</script>

<script lang="ts">
const TRACES = {
  sac: 'M5 8h14l1 12H4L5 8zM9 8V6a3 3 0 0 1 6 0v2',
  loupe: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM16 16l5 5',
  personne: 'M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM4 21c0-4 4-6 8-6s8 2 8 6',
  lieu: 'M12 21s7-6 7-11a7 7 0 1 0-14 0c0 5 7 11 7 11zM12 7.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z',
  bouclier: 'M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6l7-3zM9 12l2 2 4-4',
  retour: 'M15 5l-7 7 7 7',
  photo: 'M4 8h3l2-3h6l2 3h3v11H4V8zM12 10a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7z',
  plus: 'M12 5v14M5 12h14',
  etoile: 'M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.9L12 16.9l-5.2 2.8 1-5.9L3.5 9.7l5.9-.8z',
  partager: 'M12 15V4M8 8l4-4 4 4M5 12v8h14v-8',
  boutique: 'M4 10v10h16V10M3 10l2-6h14l2 6M3 10c0 3 4 3 4.5 0 .5 3 4 3 4.5 0 .5 3 4 3 4.5 0 .5 3 4.5 3 4.5 0M10 20v-6h4v6',
  'premiers-soins': 'M4 8h16v11H4zM9 8V5h6v3M12 10.5v6M9 13.5h6',
  mesure: 'M4 5h16v14H4zM8 9a6 6 0 0 1 8 0l-2 3h-4zM12 9.5V12',
  bebe: 'M9 9h6l1 3v9H8v-9l1-3zM10 9V7l1-3h2l1 3v2M8 15h4M8 18h4',
  hygiene: 'M8 10h8l1 2v9H7v-9l1-2zM11 10V6h2v4M9 6h6M15 6v2',
  naturel: 'M5 19c0-9 5-14 15-14 0 10-5 15-13 14M5 21c1-5 4-8 9-10',
  'materiel-pro': 'M6 4v5a4 4 0 0 0 8 0V4M10 13v3a4 4 0 0 0 8 0v-3M18 9a2 2 0 1 0 0 4 2 2 0 0 0 0-4z',
  tenues: 'M9 4L4 7l2 5 2-1v9h8v-9l2 1 2-5-5-3c-1 2-5 2-6 0z',
  papeterie: 'M6 3h12v18H6zM9 8h6M9 12h6M9 16h4',
  maison: 'M4 11l8-7 8 7v9H4zM10 20v-6h4v6',
}
</script>

<template>
  <svg
    :width="taille" :height="taille" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"
  ><path :d="TRACES[nom] ?? TRACES.boutique" /></svg>
</template>
