<script setup lang="ts">
import type { Boutique, Categorie, PageProduits } from '~/types/marche'

useHead({ titleTemplate: null, title: 'Yasal Santé boutique : les boutiques santé du quartier' })
const [{ data: categories }, { data: produits, error }, { data: boutiques }] = await Promise.all([
  useMarcheFetch<Categorie[]>('/api/v1/categories'),
  useMarcheFetch<PageProduits>('/api/v1/produits', { query: { par_page: 12 } }),
  useMarcheFetch<Boutique[]>('/api/v1/boutiques'),
])
const { mode } = usePanier()
const { position, parDistance } = usePosition()
const choisies = computed(() =>
  parDistance((boutiques.value ?? []).filter(b => mode.value === 'livraison' ? b.livre : b.retrait), b => b).slice(0, 8))
// Le visuel de l'accueil : quatre vraies photos du catalogue, de rayons différents.
const mosaique = computed(() => {
  const vues = (produits.value?.elements ?? []).filter(p => p.photo)
  const uns = vues.filter((p, i) => vues.findIndex(v => v.categorie === p.categorie) === i)
  const quatre = [...uns, ...vues.filter(p => !uns.includes(p))].slice(0, 4)
  return quatre.length === 4 ? quatre : []
})
</script>

<template>
  <div>
    <div class="reglages"><ChoixMode /><AutourDeMoi /></div>

    <section class="une" :class="{ illustree: mosaique.length }">
      <div class="une-texte">
        <h1>Les boutiques santé du quartier, livrées chez vous</h1>
        <p>Comparez les prix, commandez à plusieurs boutiques à la fois, payez à la réception.</p>
        <NuxtLink to="/recherche" class="bouton bouton-jaune">Voir tous les produits</NuxtLink>
      </div>
      <div v-if="mosaique.length" class="mosaique" aria-hidden="true">
        <PhotoProduit v-for="p in mosaique" :key="p.id" :photo="p.photo" :rayon="p.categorie" />
      </div>
    </section>

    <p v-if="error" class="alerte alerte-erreur section" role="alert">Le catalogue ne répond pas. Vérifiez votre connexion, puis rechargez la page.</p>

    <section v-if="categories?.length" class="section" aria-labelledby="titre-rayons">
      <div class="titre-section"><h2 id="titre-rayons">Que cherchez-vous ?</h2></div>
      <ul class="liste-nue rayons">
        <li v-for="c in categories" :key="c.slug">
          <NuxtLink :to="{ path: '/recherche', query: { rayon: c.slug } }" class="carte rayon">
            <PhotoProduit :photo="c.photo" :rayon="c.slug" :taille-picto="44" class="rayon-photo" />
            <span>{{ c.nom }}</span>
          </NuxtLink>
        </li>
      </ul>
    </section>

    <section v-if="produits" class="section" aria-labelledby="titre-produits">
      <div class="titre-section">
        <h2 id="titre-produits">Nouveautés</h2>
        <NuxtLink v-if="produits.total > produits.elements.length" to="/recherche">Les {{ produits.total }} produits</NuxtLink>
        <span v-else-if="produits.total" class="aide">{{ pluriel(produits.total, 'produit') }}</span>
      </div>
      <GrilleProduits v-if="produits.elements.length" :produits="produits.elements" />
      <p v-else class="carte vide">Les premières boutiques préparent leurs produits. Revenez bientôt.</p>
    </section>

    <section v-if="choisies.length" class="section" aria-labelledby="titre-boutiques">
      <div class="titre-section">
        <h2 id="titre-boutiques">{{ position ? 'Boutiques près de vous' : 'Les boutiques' }}</h2>
        <NuxtLink to="/boutiques">Toutes</NuxtLink>
      </div>
      <ul class="liste-nue boutiques">
        <li v-for="b in choisies" :key="b.id"><CarteBoutique :boutique="b" /></li>
      </ul>
    </section>

    <section class="vendre section" aria-labelledby="titre-vendre">
      <div>
        <h2 id="titre-vendre">Vous avez une boutique ?</h2>
        <p>Vendez à toute la communauté Yasal Santé.</p>
      </div>
      <NuxtLink to="/vendeur" class="bouton">Ouvrir mon espace vendeur</NuxtLink>
    </section>
  </div>
</template>

<style scoped>
.reglages { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 20px; margin-bottom: 14px; }
.une { background: var(--nuit); color: #fff; border-radius: 18px; overflow: hidden; }
.une-texte { padding: 26px 22px; }
.une h1 { font-size: clamp(2rem, 8vw, 3.1rem); line-height: 1.08; text-wrap: balance; }
.une p { color: #d5d8f0; max-width: 40ch; font-size: 1.05rem; }
.mosaique { display: grid; grid-template-columns: repeat(4, 1fr); gap: 3px; }
.mosaique > * { aspect-ratio: 1; }
.rayons { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.rayon { display: block; text-decoration: none; color: var(--texte); text-align: center; font-weight: 600; font-size: 0.94rem; }
.rayon-photo { aspect-ratio: 4 / 3; }
.rayon span:last-child { display: block; padding: 8px 4px; }
.boutiques { display: grid; gap: 14px; }
.vendre { background: var(--jaune); border-radius: 18px; padding: 24px 22px; display: grid; gap: 16px; justify-items: start; }
.vendre p { margin: 6px 0 0; }
@media (min-width: 640px) {
  .rayons { grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); }
  .boutiques { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .vendre { grid-template-columns: 1fr auto; align-items: center; }
}
@media (min-width: 860px) {
  .une.illustree { display: grid; grid-template-columns: 1.1fr 1fr; }
  .une-texte { padding: 48px 40px; align-self: center; }
  .mosaique { grid-template-columns: 1fr 1fr; }
  .mosaique > * { aspect-ratio: 5 / 4; }
}
@media (min-width: 960px) { .boutiques { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
</style>
