<script setup lang="ts">
const props = defineProps<{ valeur?: string }>()
const texte = ref(props.valeur ?? '')
// Le formulaire paraît dans l'en-tête et dans le menu : chacun son identifiant.
const id = useId()

function chercher() {
  const q = texte.value.trim()
  if (q) navigateTo({ path: '/recherche', query: { q } })
}
</script>

<template>
  <form class="recherche" role="search" @submit.prevent="chercher">
    <label :for="id" class="visuellement-cache">Rechercher un produit</label>
    <span class="champ-recherche">
      <svg class="loupe" width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></svg>
      <input :id="id" v-model="texte" type="search" placeholder="Blouse, tunique, sage-femme…" maxlength="100">
    </span>
    <button type="submit" class="bouton bouton-sourire">Rechercher</button>
  </form>
</template>

<style scoped>
.recherche { display: flex; gap: 8px; max-width: 560px; }
.recherche .bouton { flex-shrink: 0; padding: 0 1.1em; }
.champ-recherche { position: relative; flex: 1; min-width: 0; display: flex; }
.loupe { position: absolute; left: 14px; top: 50%; transform: translateY(-50%); fill: none; stroke: var(--texte-doux); stroke-width: 2.2; stroke-linecap: round; pointer-events: none; }
.recherche input {
  flex: 1; min-width: 0; min-height: 46px; padding: 0 1em 0 2.6em; border: 1.5px solid var(--bordure);
  border-radius: 999px; font: inherit; background: var(--fond-doux);
}
.recherche input:focus { outline: 3px solid var(--primaire-clair); border-color: var(--primaire); background: var(--surface); }
/* Téléphone : la loupe du champ suffit, la touche « Entrée » du clavier lance la recherche. */
@media (max-width: 600px) {
  .recherche .bouton { display: none; }
}
</style>
