<script setup lang="ts">
// Quand, où, avec qui : les trois lignes d'une mission de terrain, chacune avec son dessin.
defineProps<{ jour: string | null; debut: string | null; fin: string | null; lieu: string; referent: string }>()
</script>

<template>
  <ul class="reperes">
    <li>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2" /></svg>
      <span><strong>{{ jour ? jourLong(jour) : 'Date à fixer' }}</strong> {{ creneau(debut, fin) }}</span>
    </li>
    <li>
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s7-6.2 7-11a7 7 0 1 0-14 0c0 4.8 7 11 7 11zM12 12.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z" /></svg>
      <span>{{ lieu || 'Lieu à préciser' }}</span>
    </li>
    <li v-if="referent">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0" /></svg>
      <span>avec {{ referent }}</span>
    </li>
  </ul>
</template>

<style scoped>
.reperes { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.reperes li { display: flex; gap: 10px; align-items: flex-start; }
.reperes svg { flex: none; width: 20px; height: 20px; margin-top: 2px; fill: none; stroke: var(--primaire); stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.reperes span { min-width: 0; overflow-wrap: anywhere; }
</style>
