<script setup lang="ts">
// Ajout rapide depuis une liste : la taille ou la couleur, puis « Ajouter », sans ouvrir la fiche.
// L'ajout fait, la fenêtre laisse place au panier sur le côté. Broderie, logo et quantité se
// règlent sur la fiche, toujours à un lien.
const { produit, fermer } = useAjoutRapide()
const { ouvrir: ouvrirTiroir } = useTiroirPanier()
const { numero: numeroWhatsapp } = await useWhatsapp()
const route = useRoute()
const fenetre = ref<HTMLElement | null>(null)

watch(produit, async (p) => {
  if (!p) return
  await nextTick()
  fenetre.value?.focus()
})
watch(() => route.fullPath, fermer)
function touche(e: KeyboardEvent) {
  if (e.key === 'Escape' && produit.value) fermer()
}
onMounted(() => window.addEventListener('keydown', touche))
onBeforeUnmount(() => window.removeEventListener('keydown', touche))

function ajoute(variante: string | null) {
  const p = produit.value
  if (!p) return
  fermer()
  ouvrirTiroir({ slug: p.slug, nom: p.nom, variante, quantite: 1 })
}
</script>

<template>
  <div v-if="produit" class="fond-ajout" @click.self="fermer">
    <div ref="fenetre" class="fenetre-ajout" role="dialog" aria-modal="true" aria-labelledby="titre-ajout" tabindex="-1">
      <div class="haut">
        <p id="titre-ajout" class="titre">Ajout rapide</p>
        <button type="button" class="bouton bouton-discret fermer" aria-label="Fermer" @click="fermer">✕</button>
      </div>
      <AjoutRapide :key="produit.slug" :produit="produit" :whatsapp="numeroWhatsapp" @ajoute="ajoute" />
      <NuxtLink :to="`/produits/${produit.slug}`" class="vers-fiche">
        {{ produit.personnalisable ? 'Broder votre nom, choisir la quantité : voir la fiche' : 'Voir la fiche complète' }}
      </NuxtLink>
    </div>
  </div>
</template>

<style scoped>
.fond-ajout { position: fixed; inset: 0; z-index: 60; background: rgb(20 16 12 / 45%); display: grid; place-items: center; padding: 16px; }
.fenetre-ajout { width: min(440px, 100%); background: var(--surface); border-radius: 16px; padding: 16px 18px 18px; display: grid; gap: 8px; box-shadow: 0 16px 40px rgb(0 0 0 / 22%); outline: none; }
.haut { display: flex; align-items: center; justify-content: space-between; }
.titre { margin: 0; font-weight: 800; font-size: 1.1rem; }
.fermer { min-height: 40px; width: 40px; padding: 0; font-size: 1.1rem; }
.vers-fiche { font-weight: 650; font-size: 0.92rem; }
@media (max-width: 600px) {
  .fond-ajout { place-items: end stretch; padding: 0; }
  .fenetre-ajout { width: 100%; border-radius: 18px 18px 0 0; padding-bottom: calc(18px + env(safe-area-inset-bottom)); }
}
@media print { .fond-ajout { display: none; } }
</style>
