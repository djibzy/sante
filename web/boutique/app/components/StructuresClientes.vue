<script setup lang="ts">
// « Ils nous font confiance » : les structures clientes qui ont accepté d'être citées, réglées
// par le propriétaire dans la gestion (Vitrine). Aucune : la section n'est pas montrée.
const { structures } = await useVitrine()
const adresse = useAdresseImage()
</script>

<template>
  <section v-if="structures.length" class="confiance" aria-labelledby="titre-confiance">
    <h2 id="titre-confiance">Ils nous font confiance</h2>
    <ul>
      <li v-for="s in structures" :key="s.id" class="structure">
        <img v-if="s.logo" :src="adresse(s.logo)" :alt="s.nom" width="120" height="60" loading="lazy">
        <span v-else class="nom">{{ s.nom }}</span>
        <span v-if="s.logo" class="visuellement-cache">{{ s.nom }}</span>
        <span v-if="s.ville" class="ville">{{ s.ville }}</span>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.confiance h2 { font-size: 1.3rem; margin: 0 0 12px; }
.confiance ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 150px), 1fr)); }
.structure { display: grid; justify-items: center; align-content: center; gap: 4px; min-height: 96px; padding: 12px; border: 1px solid var(--bordure); border-radius: 10px; background: #fff; text-align: center; }
.structure img { max-width: 120px; max-height: 60px; width: auto; height: auto; object-fit: contain; }
.nom { font-weight: 750; }
.ville { color: var(--texte-doux); font-size: 0.85rem; }
</style>
