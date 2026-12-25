<script setup lang="ts">
import type { Produit } from '~/types/marche'

// « rayon » : dans une boutique, on dit le rayon plutôt que le nom de la boutique.
const props = defineProps<{ produit: Produit, rayon?: boolean }>()
const { ajouter } = usePanier()
const lien = computed(() => `/produits/${props.produit.id}`)
const aChoisir = computed(() => props.produit.choix.length > 0)
const prixVariables = computed(() => props.produit.choix.some(c => c.prix !== props.produit.prix))
const sousTitre = computed(() => props.rayon ? CATEGORIES[props.produit.categorie] : props.produit.boutique.nom)
</script>

<template>
  <article class="carte produit">
    <PhotoProduit :photo="produit.photo" :rayon="produit.categorie" class="vignette" />
    <div class="texte">
      <h3><NuxtLink :to="lien">{{ produit.nom }}</NuxtLink></h3>
      <p class="aide">{{ sousTitre }}<template v-if="!produit.boutique.livre"><br>Retrait seulement</template></p>
      <div class="bas-carte">
        <span class="prix"><small v-if="prixVariables">dès </small>{{ prixF(produit.prix) }}</span>
        <span v-if="produit.epuise" class="pastille pastille-attente">Épuisé</span>
        <NuxtLink v-else-if="aChoisir" :to="lien" class="plus" :aria-label="`Choisir : ${produit.nom}`"><Picto nom="plus" /></NuxtLink>
        <button v-else type="button" class="plus" :aria-label="`Ajouter au panier : ${produit.nom}`" @click="ajouter(produit)"><Picto nom="plus" /></button>
      </div>
    </div>
  </article>
</template>

<style scoped>
.produit { position: relative; display: flex; flex-direction: column; }
.vignette { aspect-ratio: 1; }
.texte { padding: 12px; display: flex; flex-direction: column; flex: 1; }
h3 { font-family: var(--police); font-size: 1rem; line-height: 1.25; letter-spacing: 0; margin: 0 0 4px; overflow-wrap: anywhere; }
h3 a { color: inherit; text-decoration: none; }
h3 a::after { content: ''; position: absolute; inset: 0; border-radius: var(--rayon); }
.aide { margin: 0 0 12px; }
.bas-carte { margin-top: auto; display: flex; align-items: center; justify-content: space-between; gap: 6px; flex-wrap: wrap; }
.prix small { font-weight: 500; color: var(--texte-doux); }
.plus {
  position: relative; z-index: 1; width: 48px; height: 48px; display: grid; place-items: center; flex: none;
  border: 0; border-radius: 10px; background: var(--jaune); color: var(--texte); cursor: pointer;
}
.plus:hover { background: var(--jaune-fonce); }
.plus:active { transform: scale(0.94); }
</style>
