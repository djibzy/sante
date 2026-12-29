<script setup lang="ts">
import type { Boutique, PageProduits } from '~/types/marche'

const slug = String(useRoute().params.slug)
const page = ref(1)
const [{ data: boutique, error }, { data: produits }] = await Promise.all([
  useMarcheFetch<Boutique>(`/api/v1/boutiques/${encodeURIComponent(slug)}`),
  useMarcheFetch<PageProduits>('/api/v1/produits', { query: { boutique: slug, page, par_page: 24 } }),
])
if (error.value) throw createError({ statusCode: error.value.statusCode ?? 500, fatal: true })
useSeoMeta({ title: () => boutique.value?.nom ?? 'Boutique', description: () => boutique.value?.description || undefined })
const photoAbsolue = useAdressePhoto()
useSeoMeta({ ogTitle: () => boutique.value?.nom, ogImage: () => (boutique.value?.photo ? photoAbsolue(boutique.value.photo) : undefined) })
const { distance, resume } = usePosition()
const pages = computed(() => Math.ceil((produits.value?.total ?? 0) / 24))
const itineraire = computed(() => {
  const b = boutique.value
  return b && b.latitude !== null && b.longitude !== null
    ? `https://www.openstreetmap.org/?mlat=${b.latitude}&mlon=${b.longitude}#map=17/${b.latitude}/${b.longitude}`
    : ''
})
</script>

<template>
  <div v-if="boutique">
    <NuxtLink to="/boutiques" class="retour"><Picto nom="retour" /> Boutiques</NuxtLink>
    <section class="fiche">
      <PhotoProduit v-if="boutique.photo" :photo="boutique.photo" class="facade" />
      <div class="fiche-texte">
        <InfosBoutique :boutique="boutique" />
        <h1>{{ boutique.nom }}</h1>
        <p>{{ TYPES_BOUTIQUE[boutique.type] }}<template v-if="distance(boutique) !== null">, {{ boutique.quartier }}</template></p>
        <p v-if="texteHoraires(boutique)">Heures d'ouverture : {{ texteHoraires(boutique) }}</p>
        <p>{{ resume(boutique) }}</p>
        <p v-if="boutique.livre">Livraison : {{ fraisLivraison(boutique) }}</p>
        <p v-if="boutique.zones_livraison.length">{{ boutique.zones_livraison.map(z => `${z.nom} : ${z.prix ? prixF(z.prix) : 'offerte'}`).join(', ') }}</p>
        <p v-if="boutique.adresse">{{ boutique.adresse }}</p>
        <p v-if="itineraire"><a :href="itineraire" target="_blank" rel="noopener">Voir sur la carte</a></p>
        <p v-if="boutique.description" class="description">{{ boutique.description }}</p>
        <p class="partage"><Partager :titre="boutique.nom" :detail="`${boutique.quartier}, sur le marché Yasal`" :photo="boutique.photo" /></p>
      </div>
    </section>
    <section class="section" aria-labelledby="titre-produits">
      <div class="titre-section">
        <h2 id="titre-produits">Tous les produits</h2>
        <span v-if="produits" class="aide">{{ pluriel(produits.total, 'produit') }}</span>
      </div>
      <GrilleProduits v-if="produits?.elements.length" :produits="produits.elements" rayon />
      <p v-else class="carte vide">Cette boutique n'a pas encore de produit en vente.</p>
      <div v-if="pages > 1" class="choix pages">
        <button type="button" :disabled="page <= 1" @click="page--">Précédent</button>
        <span>Page {{ page }} sur {{ pages }}</span>
        <button type="button" :disabled="page >= pages" @click="page++">Suivant</button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.fiche { background: var(--nuit); color: #fff; border-radius: 18px; overflow: hidden; }
.facade { aspect-ratio: 2 / 1; }
.fiche-texte { padding: 22px; }
.fiche h1 { margin: 12px 0 10px; font-size: clamp(2rem, 7vw, 2.8rem); overflow-wrap: anywhere; }
.fiche p { margin: 0 0 4px; color: #d5d8f0; }
.fiche a:not(.bouton) { color: var(--jaune); }
.fiche .partage { margin-top: 14px; }
.description { padding-top: 8px; white-space: pre-line; }
.pages { justify-content: center; align-items: center; gap: 14px; margin-top: 24px; }
@media (min-width: 800px) {
  .fiche:has(.facade) { display: grid; grid-template-columns: 1fr 1fr; }
  .facade { aspect-ratio: auto; min-height: 320px; position: relative; }
  .facade :deep(img) { position: absolute; inset: 0; }
  .fiche-texte { padding: 34px; }
}
</style>
