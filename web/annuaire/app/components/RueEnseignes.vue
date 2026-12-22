<script setup lang="ts">
// Le dessin du haut de page : une rue de Bamako et ses enseignes. Décor seulement.
const FONCE = '#1d1a17'
const ENSEIGNES = [
  { x: 70, y: 58, l: 150, nom: 'CSCom', fond: '#faf7f1', encre: FONCE },
  { x: 250, y: 84, l: 156, nom: 'Pharmacie', fond: '#0b6b6b', encre: '#fff' },
  { x: 424, y: 40, l: 160, nom: 'Clinique', fond: '#d02038', encre: '#fff' },
  { x: 634, y: 70, l: 170, nom: 'Hôpital', fond: '#1b4f8f', encre: '#fff' },
  { x: 850, y: 50, l: 130, nom: 'Cabinet', fond: '#f89800', encre: FONCE },
  { x: 1026, y: 78, l: 140, nom: 'CSRéf', fond: '#faf7f1', encre: FONCE },
]
</script>

<template>
  <div class="cadre" aria-hidden="true">
    <svg viewBox="0 0 1240 212">
      <path d="M0 212V120h90V80h150v40h130V60h180v60h120V90h170v30h130V70h140v50h130v92z" fill="#126a3f" />
      <g v-for="e in ENSEIGNES" :key="e.nom">
        <path :d="`M${e.x + e.l / 2 - 5} ${e.y + 60}h10V212h-10z`" :fill="FONCE" />
        <rect :x="e.x + 8" :y="e.y + 8" :width="e.l" height="66" fill="#0e5633" />
        <rect :x="e.x" :y="e.y" :width="e.l" height="66" :fill="e.fond" />
        <rect :x="e.x + 6" :y="e.y + 6" :width="e.l - 12" height="54" fill="none" :stroke="e.encre" stroke-opacity=".35" stroke-width="1.5" />
        <text :x="e.x + e.l / 2" :y="e.y + 42" text-anchor="middle" font-size="26" :fill="e.encre">{{ e.nom }}</text>
      </g>
    </svg>
  </div>
</template>

<style scoped>
.cadre { overflow: hidden; margin-top: 20px; }
svg { width: 100%; min-width: 760px; max-width: none; }
text { font-family: var(--police-titres); font-weight: 600; }
</style>
