<script setup lang="ts">
// L'image de l'accueil : les tenues de Bibou et les affiches de Campagnes sur un même fil.
import type { Forme } from '~/utils/vetements'

/** Hauteur du fil à cette abscisse (il s'affaisse au milieu), dans le cadre de 1280 × 480. */
const fil = (x: number) => 46 + 150 * (x / 1280) * (1 - x / 1280)

const TENUES = ([
  { x: 108, forme: 'tunique', hex: '#e58fa5', echelle: 2.6 },
  { x: 575, forme: 'blouse', hex: '#ffffff', echelle: 3.2, prenom: 'Aminata' },
  { x: 1026, forme: 'tunique', hex: '#1f4fa8', echelle: 2.6, prenom: 'Moussa' },
  { x: 1226, forme: 'tunique', hex: '#f89800', echelle: 2.45 },
] as { x: number, forme: Forme, hex: string, echelle: number, prenom?: string }[])
  .map(t => ({ ...t, gauche: t.x - 50 * t.echelle, haut: fil(t.x) - 15 * t.echelle }))
const LARGEUR = 212
const AFFICHES = [{ x: 232, image: 'quiz' }, { x: 708, image: 'virus' }]
  .map(a => ({ ...a, y: fil(a.x + LARGEUR / 2) - 2 }))
const PINCES = [
  ...TENUES.flatMap(t => [-19, 19].map(d => ({ x: t.x + d * t.echelle, decalage: 14, hauteur: 34 }))),
  ...AFFICHES.flatMap(a => [9, LARGEUR - 9].map(d => ({ x: a.x + d, decalage: 20, hauteur: 29 }))),
].map(p => ({ ...p, y: fil(p.x) - p.decalage }))
</script>

<template>
  <div class="scene">
    <svg viewBox="0 0 1280 480" role="img" aria-label="Des tenues médicales et des affiches de prévention accrochées à un même fil">
      <path d="M0 0H620L300 480H0ZM790 0H1010L690 480H470Z" fill="#1d8a55" />
      <g fill="#0e5633">
        <path v-for="t in TENUES" :key="t.x" :d="CONTOURS[t.forme]" :transform="`translate(${t.gauche + 26} ${t.haut + 22}) scale(${t.echelle})`" />
        <rect v-for="a in AFFICHES" :key="a.x" :x="a.x + 20" :y="a.y + 20" :width="LARGEUR" :height="LARGEUR * 1.25" />
      </g>
      <path d="M0 46Q640 121 1280 46" fill="none" stroke="#e8b95a" stroke-width="4" />
      <path d="M0 46Q640 121 1280 46" fill="none" stroke="#8a5c0c" stroke-width="4" stroke-dasharray="3 9" />
      <g v-for="t in TENUES" :key="t.x" :transform="`translate(${t.gauche} ${t.haut}) scale(${t.echelle})`">
        <TenueDessinee :forme="t.forme" :hex="t.hex" :prenom="t.prenom" />
      </g>
      <image v-for="a in AFFICHES" :key="a.image" :href="`/campagnes/${a.image}.webp`" :x="a.x" :y="a.y" :width="LARGEUR" :height="LARGEUR * 1.25" />
      <g v-for="p in PINCES" :key="p.x" :transform="`translate(${p.x} ${p.y})`">
        <path :d="`M-5 0h10l-1 ${p.hauteur}h-8Z`" fill="#e9cf9c" />
        <path :d="`M1 0h4l-1 ${p.hauteur}h-3Z`" fill="#c49a52" />
      </g>
    </svg>
  </div>
</template>

<style scoped>
/* Sur un téléphone, l'image garde sa taille et se cadre sur la blouse du milieu. */
.scene { position: relative; left: 50%; width: max(100%, 1000px); aspect-ratio: 1280 / 480; transform: translateX(-50%); }
.scene svg { width: 100%; height: 100%; max-width: none; }
</style>
