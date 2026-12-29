<script setup lang="ts">
import type { Rayon } from '~/types/catalogue'

useSeoMeta({ title: 'Tenues médicales', description: 'Blouses, tuniques, pantalons, tenues de bloc, chaussures et accessoires pour tous les métiers de la santé.' })
const { data: rayons } = await useBoutiqueFetch<Rayon[]>('/api/v1/rayons')
const CADRE = { univers: 'tenues' }
const tenues = computed(() => (rayons.value ?? []).filter(r => r.univers === 'tenues'))
</script>

<template>
  <section class="conteneur">
    <EnteteListe titre="Tenues médicales" description="Choisissez par type de vêtement ou par métier. Tout ce qui est marqué Personnalisable se brode à votre nom." />
    <div class="raccourcis">
      <NuxtLink to="/composer" class="raccourci">
        <strong>Composer ma tenue</strong>
        <span>Habillez le mannequin, femme ou homme, et voyez le prix.</span>
      </NuxtLink>
      <NuxtLink to="/ma-photo" class="raccourci">
        <strong>Une tenue vue en photo ?</strong>
        <span>Montrez-la : nous la cherchons dans la boutique.</span>
      </NuxtLink>
      <NuxtLink to="/collection" class="raccourci">
        <strong>Collection</strong>
        <span>Wax, essentielle, confort : nos séries.</span>
      </NuxtLink>
    </div>
    <LienOutil :vers="OUTIL_MOCKUPS" titre="Voir mon nom sur la blouse" texte="Votre nom, votre fonction et votre logo sur nos modèles, en photo." />
    <h2>Par type</h2>
    <div class="tuiles">
      <NuxtLink v-for="r in tenues" :key="r.slug" :to="`/rayons/${r.slug}`" class="tuile">
        <ChartePictogramme :type="r.slug" :taille="52" />
        <span><strong>{{ r.nom }}</strong><small>{{ r.nombre_produits }} articles</small></span>
      </NuxtLink>
    </div>
    <h2>Toutes les tenues</h2>
    <ListeProduits :cadre="CADRE" tuile-equipe />
    <LienGuideTailles />
  </section>
</template>

<style scoped>
.raccourcis { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); margin-bottom: 8px; }
.raccourci { display: grid; gap: 2px; padding: 14px 16px; border-radius: var(--rayon); background: var(--primaire-clair); color: var(--primaire-fonce); text-decoration: none; }
.raccourci:hover { box-shadow: inset 0 0 0 2px var(--primaire); }
.raccourci span { font-size: 0.92rem; }
.tuiles { display: grid; gap: 10px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 220px), 1fr)); }
.tuile { display: flex; align-items: center; gap: 12px; padding: 12px; border: 1px solid var(--bordure); border-radius: var(--rayon); color: inherit; text-decoration: none; background: var(--surface); }
.tuile:hover { border-color: var(--primaire); }
.tuile strong, .tuile small { display: block; }
.tuile small { color: var(--texte-doux); }
</style>
