<script setup lang="ts">
import type { ProduitResume } from '~/types/catalogue'

// « tuileEquipe » : après les quatre premiers articles, une tuile qui propose d'habiller toute
// une équipe (devis pour les structures).
defineProps<{ produits: ProduitResume[], tuileEquipe?: boolean }>()
</script>

<template>
  <div v-if="produits.length" class="grille">
    <template v-for="(produit, i) in produits" :key="produit.id">
      <CarteProduit :produit="produit" />
      <NuxtLink v-if="tuileEquipe && i === Math.min(3, produits.length - 1)" to="/commande-equipe" class="tuile-equipe">
        <span class="titre-tuile">Habiller toute l'équipe ?</span>
        <span>Un nom brodé par personne, votre logo, le prix professionnel et un devis à votre en-tête.</span>
        <span class="action-tuile">Préparer la commande de l'équipe</span>
      </NuxtLink>
    </template>
  </div>
  <p v-else class="vide">Aucun produit ne correspond.</p>
</template>

<style scoped>
.grille { display: grid; gap: 28px 18px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 220px), 1fr)); }
/* Téléphone : deux articles par rangée, comme dans les grandes boutiques, pour comparer d'un coup d'œil. */
@media (max-width: 560px) { .grille { gap: 22px 12px; grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.tuile-equipe {
  display: grid; align-content: center; gap: 10px; padding: 20px; border-radius: var(--rayon);
  background: var(--banco); color: var(--coton); text-decoration: none; min-height: 220px;
}
.tuile-equipe:hover { color: var(--coton); }
.tuile-equipe:hover .action-tuile { text-decoration: underline; }
.titre-tuile { font-family: var(--police-titres, inherit); font-size: 1.25rem; font-weight: 700; }
.action-tuile { font-weight: 750; color: var(--or-clair); }
.vide { color: var(--texte-doux); padding: 2rem 0; }
</style>
