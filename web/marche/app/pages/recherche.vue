<script setup lang="ts">
import type { Categorie, PageProduits } from '~/types/marche'

// La recherche, les rayons et tout le catalogue : l'adresse porte les filtres, elle se partage.
const route = useRoute()
const rayon = computed(() => String(route.query.rayon ?? ''))
const q = computed(() => String(route.query.q ?? '').slice(0, 100))
const tri = computed(() => ['prix_croissant', 'prix_decroissant'].includes(String(route.query.tri)) ? String(route.query.tri) : 'nouveautes')
const page = computed(() => Math.max(1, Math.trunc(Number(route.query.page)) || 1))
const { data: categories } = await useMarcheFetch<Categorie[]>('/api/v1/categories')
const { data, error, status } = await useMarcheFetch<PageProduits>('/api/v1/produits', {
  query: computed(() => ({ q: q.value || undefined, categorie: rayon.value || undefined, tri: tri.value, page: page.value, par_page: 24 })),
})
const titre = computed(() => q.value ? `«\u00a0${q.value}\u00a0»` : CATEGORIES[rayon.value] ?? 'Tous les produits')
useSeoMeta({ title: titre, robots: () => (q.value ? 'noindex' : 'index') })
const pages = computed(() => Math.max(1, Math.ceil((data.value?.total ?? 0) / 24)))
const avec = (filtres: Record<string, string | number | undefined>) => ({
  path: '/recherche', query: { ...route.query, page: undefined, ...filtres },
})
const TRIS = { nouveautes: 'Nouveautés', prix_croissant: 'Le moins cher', prix_decroissant: 'Le plus cher' }
</script>

<template>
  <div>
    <nav class="choix rayons" aria-label="Rayons">
      <NuxtLink :to="avec({ rayon: undefined })" :aria-current="rayon ? undefined : 'page'">Tout</NuxtLink>
      <NuxtLink v-for="c in categories" :key="c.slug" :to="avec({ rayon: c.slug })" :aria-current="rayon === c.slug ? 'page' : undefined">{{ c.nom }}</NuxtLink>
    </nav>
    <div class="titre-section">
      <h1>{{ titre }}</h1>
      <span v-if="data" class="aide" role="status">{{ pluriel(data.total, 'produit') }}</span>
    </div>
    <div class="champ tri">
      <label for="tri">Trier</label>
      <select id="tri" :value="tri" @change="navigateTo(avec({ tri: ($event.target as HTMLSelectElement).value }))">
        <option v-for="(nom, cle) in TRIS" :key="cle" :value="cle">{{ nom }}</option>
      </select>
    </div>
    <p v-if="error" class="alerte alerte-erreur" role="alert">{{ messageErreur(error) }}</p>
    <template v-else-if="data">
      <GrilleProduits v-if="data.elements.length" :produits="data.elements" :class="{ attente: status === 'pending' }" />
      <div v-else class="carte vide">
        <p>Aucun produit trouvé. Essayez un mot plus simple, ou un autre rayon.</p>
        <NuxtLink to="/recherche" class="bouton bouton-secondaire">Voir tous les produits</NuxtLink>
      </div>
      <nav v-if="pages > 1" class="choix pages" aria-label="Pages">
        <NuxtLink v-if="page > 1" :to="avec({ page: page - 1 })" rel="prev">Précédent</NuxtLink>
        <span>Page {{ page }} sur {{ pages }}</span>
        <NuxtLink v-if="page < pages" :to="avec({ page: page + 1 })" rel="next">Suivant</NuxtLink>
      </nav>
    </template>
  </div>
</template>

<style scoped>
.rayons { margin-bottom: 22px; }
h1 { margin: 0; overflow-wrap: anywhere; }
@media (max-width: 759px) {
  .rayons { flex-wrap: nowrap; overflow-x: auto; margin-inline: -16px; padding: 2px 16px 8px; }
  .rayons a { white-space: nowrap; }
}
.tri { display: flex; align-items: center; gap: 10px; }
.tri select { width: auto; }
.attente { opacity: 0.6; }
.pages { justify-content: center; align-items: center; gap: 14px; margin-top: 26px; }
</style>
