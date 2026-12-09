<script setup lang="ts">
// Liens vers les pages de la boutique sur les réseaux sociaux, réglés par le propriétaire. Rien
// de réglé : rien n'est montré. Icônes simples dessinées ici, sans script ni image d'un tiers.
const { reseaux } = await useReglagesBoutique()
const ICONES: Record<string, string> = {
  facebook: 'M14 8h3V4h-3a4 4 0 0 0-4 4v2H8v4h2v6h4v-6h3l1-4h-4V8z',
  instagram: 'M7 3h10a4 4 0 0 1 4 4v10a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4V7a4 4 0 0 1 4-4zm5 5a4 4 0 1 0 0 8 4 4 0 0 0 0-8zm5.5-2.5v.01',
  tiktok: 'M14 3v11.5a3.5 3.5 0 1 1-3-3.46M14 3c.5 2.6 2.3 4.2 5 4.5',
  youtube: 'M3 8.5C3 6.6 4.6 5 6.5 5h11C19.4 5 21 6.6 21 8.5v7c0 1.9-1.6 3.5-3.5 3.5h-11A3.5 3.5 0 0 1 3 15.5zM10 9v6l5-3z',
  linkedin: 'M4 9h4v11H4zM6 3.5a2 2 0 1 1 0 4 2 2 0 0 1 0-4zM10 9h4v1.8c.6-1.1 2-2 3.6-2 2.6 0 3.4 1.7 3.4 4.2v7h-4v-6c0-1.3-.3-2.3-1.6-2.3-1.4 0-1.4 1.1-1.4 2.3v6h-4z',
}
</script>

<template>
  <ul v-if="reseaux.length" class="liens-reseaux">
    <li v-for="r in reseaux" :key="r.nom">
      <a :href="r.lien" target="_blank" rel="noopener" :aria-label="`Bibou sur ${r.titre}`" :title="r.titre">
        <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path :d="ICONES[r.nom]" /></svg>
      </a>
    </li>
  </ul>
</template>

<style scoped>
.liens-reseaux { list-style: none; margin: 6px 0 0; padding: 0; display: flex; flex-wrap: wrap; gap: 8px; }
.liens-reseaux a {
  display: inline-flex; align-items: center; justify-content: center; width: 44px; height: 44px;
  border-radius: 50%; border: 1.5px solid currentColor; color: inherit;
}
.liens-reseaux svg { fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
</style>
