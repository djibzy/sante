<script setup lang="ts">
import type { Boutique, Categorie, PageProduits } from '~/types/marche'

// La recherche, les rayons et tout le catalogue : l'adresse porte les filtres, elle se partage.
const route = useRoute()
const rayon = computed(() => String(route.query.rayon ?? ''))
const q = computed(() => String(route.query.q ?? '').slice(0, 100))
const tri = computed(() => ['prix_croissant', 'prix_decroissant'].includes(String(route.query.tri)) ? String(route.query.tri) : 'nouveautes')
const page = computed(() => Math.max(1, Math.trunc(Number(route.query.page)) || 1))
// Les filtres de l'adresse, tels que l'API les attend : une valeur illisible est oubliée.
const nombre = (v: unknown) => (/^\d{1,7}$/.test(String(v ?? '')) ? Number(v) : undefined)
const filtres = computed(() => ({
  quartier: String(route.query.quartier ?? '').slice(0, 80) || undefined,
  prix_min: nombre(route.query.prix_min),
  prix_max: nombre(route.query.prix_max),
  verifiee: route.query.verifiee === '1' || undefined,
  ouverte: route.query.ouverte === '1' || undefined,
}))
const actifs = computed(() => Object.values(filtres.value).filter(v => v !== undefined).length)
const [{ data: categories }, { data: boutiques }, { data, error, status }] = await Promise.all([
  useMarcheFetch<Categorie[]>('/api/v1/categories'),
  useMarcheFetch<Boutique[]>('/api/v1/boutiques'),
  useMarcheFetch<PageProduits>('/api/v1/produits', {
    query: computed(() => ({
      q: q.value || undefined, categorie: rayon.value || undefined, ...filtres.value, tri: tri.value, page: page.value, par_page: 24,
    })),
  }),
])
const quartiers = computed(() => [...new Set((boutiques.value ?? []).map(b => b.quartier))].sort((a, b) => a.localeCompare(b, 'fr')))
const choix = reactive({ quartier: '', prix_min: '' as number | '', prix_max: '' as number | '', verifiee: false, ouverte: false })
watch(filtres, (f) => {
  Object.assign(choix, { quartier: f.quartier ?? '', prix_min: f.prix_min ?? '', prix_max: f.prix_max ?? '', verifiee: !!f.verifiee, ouverte: !!f.ouverte })
}, { immediate: true })
const filtrer = () => navigateTo(avec({
  quartier: choix.quartier || undefined, prix_min: choix.prix_min === '' ? undefined : choix.prix_min, prix_max: choix.prix_max === '' ? undefined : choix.prix_max,
  verifiee: choix.verifiee ? 1 : undefined, ouverte: choix.ouverte ? 1 : undefined,
}))
const sansFiltre = computed(() => avec({ quartier: undefined, prix_min: undefined, prix_max: undefined, verifiee: undefined, ouverte: undefined }))
const titre = computed(() => q.value ? `«\u00a0${q.value}\u00a0»` : CATEGORIES[rayon.value] ?? 'Tous les produits')
useSeoMeta({ title: titre, robots: () => (q.value ? 'noindex' : 'index') })
const pages = computed(() => Math.max(1, Math.ceil((data.value?.total ?? 0) / 24)))
const avec = (filtres: Record<string, string | number | undefined>) => ({
  path: '/recherche', query: { ...route.query, page: undefined, ...filtres },
})
// Le navigateur peut signaler la valeur déjà affichée quand la page s'anime : rien à faire alors.
const trier = (choisi: string) => (choisi === tri.value ? undefined : navigateTo(avec({ tri: choisi })))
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
    <details class="carte bloc filtres" :open="actifs > 0">
      <summary>Filtrer<template v-if="actifs"> ({{ actifs }})</template></summary>
      <form @submit.prevent="filtrer">
        <div class="grille-champs">
          <div class="champ">
            <label for="f-quartier">Quartier</label>
            <select id="f-quartier" v-model="choix.quartier">
              <option value="">Tous</option>
              <option v-for="nom in quartiers" :key="nom" :value="nom">{{ nom }}</option>
            </select>
          </div>
          <div class="champ">
            <label for="f-min">Prix à partir de (F)</label>
            <input id="f-min" v-model="choix.prix_min" type="number" inputmode="numeric" min="0" max="50000000">
          </div>
          <div class="champ">
            <label for="f-max">Prix jusqu'à (F)</label>
            <input id="f-max" v-model="choix.prix_max" type="number" inputmode="numeric" min="0" max="50000000">
          </div>
        </div>
        <label class="case"><input v-model="choix.ouverte" type="checkbox"><span>Boutiques ouvertes en ce moment</span></label>
        <label class="case"><input v-model="choix.verifiee" type="checkbox"><span>Boutiques vérifiées seulement</span></label>
        <div class="boutons">
          <button type="submit" class="bouton">Voir les produits</button>
          <NuxtLink v-if="actifs" :to="sansFiltre" class="bouton bouton-discret">Tout effacer</NuxtLink>
        </div>
      </form>
    </details>
    <div class="champ tri">
      <label for="tri">Trier</label>
      <select id="tri" :value="tri" @change="trier(($event.target as HTMLSelectElement).value)">
        <option v-for="(nom, cle) in TRIS" :key="cle" :value="cle">{{ nom }}</option>
      </select>
    </div>
    <p v-if="error" class="alerte alerte-erreur" role="alert">{{ messageErreur(error) }}</p>
    <template v-else-if="data">
      <p v-if="data.medicament" class="alerte alerte-info">Les médicaments ne se vendent pas en ligne : demandez-les au comptoir d'une pharmacie.</p>
      <p v-if="data.approchant" class="alerte alerte-info">Rien ne s'appelle exactement ainsi. Voici ce qui s'en approche.</p>
      <GrilleProduits v-if="data.elements.length" :produits="data.elements" :class="{ attente: status === 'pending' }" />
      <div v-else class="carte vide">
        <p>Aucun produit trouvé. {{ actifs ? 'Enlevez un filtre, ou essayez un autre rayon.' : 'Essayez un mot plus simple, ou un autre rayon.' }}</p>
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
.filtres { margin-bottom: 14px; padding: 4px 18px; }
.filtres summary { min-height: 44px; display: flex; align-items: center; font-weight: 650; cursor: pointer; }
.filtres form { padding: 8px 0 14px; }
.tri { display: flex; align-items: center; gap: 10px; }
.tri select { width: auto; }
.attente { opacity: 0.6; }
.pages { justify-content: center; align-items: center; gap: 14px; margin-top: 26px; }
</style>
