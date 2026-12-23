<script setup lang="ts">
import type { PageProduits, ProduitResume } from '~/types/catalogue'

// « Collection » : toutes les séries de la maison (Wax, Essentielle…), chacune avec ses premiers
// articles. Une nouvelle collection paraît ici dès qu'un article en porte le nom.
useSeoMeta({ title: 'Collection', description: 'Les collections de Bibou : wax, essentielle, confort stretch. Des tenues médicales pensées et brodées à Bamako.' })
const { data: page } = await useBoutiqueFetch<PageProduits>('/api/v1/produits', { query: { par_page: 1 } })
const noms = computed(() => page.value?.facettes.collections ?? [])
const { data: articles } = await useBoutiqueFetch<PageProduits>('/api/v1/produits', { query: { univers: 'tenues', par_page: 60 } })
const adresse = useAdresseImage()
const premiers = (nom: string) => (articles.value?.elements ?? []).filter(p => p.collection === nom).slice(0, 3)
const teinte = (p: ProduitResume) => p.couleurs.find(c => c.hex) ?? null
</script>

<template>
  <section class="conteneur">
    <EnteteListe titre="Collection" description="Nos séries de tenues, chacune avec son esprit. Choisissez-en une pour voir tous ses articles." />
    <ul v-if="noms.length" class="collections">
      <li v-for="c in noms" :key="c.valeur">
        <NuxtLink :to="`/collection/${encodeURIComponent(c.valeur)}`" class="collection">
          <span class="visuels" aria-hidden="true">
            <span v-for="p in premiers(c.valeur)" :key="p.slug" class="visuel">
              <img v-if="p.image" :src="adresse(p.image.url)" alt="" loading="lazy">
              <VisuelArticle
                v-else-if="formeArticle(p.rayon_slug, p.slug)" :forme="formeArticle(p.rayon_slug, p.slug)!"
                :hex="teinte(p)?.hex ?? '#f1f0f6'" :couleur="teinte(p)?.nom" :genre="p.genre" fond
              />
              <ChartePictogramme v-else :type="p.rayon_slug" :taille="56" />
            </span>
          </span>
          <span class="texte">
            <strong>{{ c.libelle }}</strong>
            <span v-if="DESCRIPTIONS_COLLECTIONS[c.valeur]">{{ DESCRIPTIONS_COLLECTIONS[c.valeur] }}</span>
            <small>{{ c.nombre }} article{{ c.nombre > 1 ? 's' : '' }}</small>
          </span>
        </NuxtLink>
      </li>
    </ul>
    <p v-else class="aide">Nos collections arrivent bientôt. En attendant, voyez <NuxtLink to="/tenues-medicales">toutes les tenues</NuxtLink>.</p>
    <LienGuideTailles />
  </section>
</template>

<style scoped>
.collections { list-style: none; margin: 0; padding: 0; display: grid; gap: 18px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 320px), 1fr)); }
.collection { display: grid; border-radius: var(--rayon); overflow: hidden; border: 1px solid var(--bordure); background: var(--surface); color: inherit; text-decoration: none; height: 100%; align-content: start; }
.collection:hover { border-color: var(--primaire); }
.visuels { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 2px; background: var(--fond-doux); }
.visuel { display: grid; place-items: center; aspect-ratio: 4 / 5; overflow: hidden; }
.visuel img { width: 100%; height: 100%; object-fit: cover; }
.texte { display: grid; gap: 4px; padding: 14px 16px; color: var(--texte-doux); }
.texte strong { color: var(--texte); font-size: 1.2rem; }
</style>
