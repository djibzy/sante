<script setup lang="ts">
// Mode aperçu du propriétaire : rappelé sur chaque page, avec de quoi en sortir.
const { actif, quitter } = useApercu()

async function sortir() {
  quitter()
  await nextTick() // le cookie est écrit avant de recharger
  // Les pages déjà chargées contiennent les produits d'essai : on recharge la boutique.
  window.location.reload()
}
</script>

<template>
  <div v-if="actif" class="bandeau-apercu" role="status">
    <div class="conteneur contenu">
      <p>
        <strong>Mode aperçu</strong> : vous voyez aussi les articles « À publier » et « Essai »,
        visibles par vous seul. Le public voit la boutique habituelle. Vos commandes et vos devis
        ne partent pas : rien n'est enregistré, envoyé ni compté dans les ventes.
      </p>
      <span class="actions">
        <NuxtLink to="/gestion/reglages#apercu">Réglages</NuxtLink>
        <button type="button" class="bouton bouton-discret" @click="sortir">Quitter l'aperçu</button>
      </span>
    </div>
  </div>
</template>

<style scoped>
.bandeau-apercu { background: #5b2a86; color: #fff; font-size: 0.9rem; }
.contenu { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 16px; padding-top: 8px; padding-bottom: 8px; }
.contenu p { margin: 0; flex: 1 1 320px; }
.actions { display: flex; align-items: center; gap: 12px; }
.actions a { color: #fff; }
.bandeau-apercu .actions .bouton { background: #fff; color: #5b2a86; }
</style>
