<script setup lang="ts">
import type { Rayon } from '~/types/catalogue'

// Plan du site : toutes les pages de la boutique sur une seule page, rayons compris.
useSeoMeta({ title: 'Plan du site', description: 'Toutes les pages de Bibou : rayons, services, aide et informations légales.' })
const { data: rayons } = await useBoutiqueFetch<Rayon[]>('/api/v1/rayons')
const outilsOuverts = useOutilsOuverts()
const GROUPES = [
  {
    titre: 'Acheter',
    liens: [
      { nom: 'Accueil', vers: '/' }, { nom: 'Tenues médicales', vers: '/tenues-medicales' },
      { nom: 'Kits et matériel', vers: '/univers/equipement' }, { nom: 'Papeterie', vers: '/univers/papeterie' },
      { nom: 'Offrir un cadeau', vers: '/offrir' },
      { nom: 'Nouveautés', vers: '/nouveautes' }, { nom: 'Promotions', vers: '/promotions' },
      { nom: 'Explorer par couleur', vers: '/explorer' }, { nom: 'Composer une tenue', vers: '/composer' },
      { nom: 'Trouver une tenue en photo', vers: '/ma-photo' }, { nom: 'Collection', vers: '/collection' },
    ],
  },
  {
    titre: 'Pour les structures',
    liens: [
      { nom: 'Habiller toute l\'équipe', vers: '/commande-equipe' }, { nom: 'Broderie et logo', vers: '/broderie' },
      { nom: 'Votre structure à vos couleurs', vers: '/a-vos-couleurs' }, { nom: 'Nos autres services', vers: '/services' },
    ],
  },
  {
    titre: 'Aide',
    liens: [
      { nom: 'Suivre ma commande', vers: '/mes-commandes' }, { nom: 'Questions fréquentes', vers: '/questions-frequentes' },
      { nom: 'Guide des tailles', vers: '/guide-des-tailles' }, { nom: 'Nous contacter', vers: '/contact' }, { nom: 'Conseils', vers: '/conseils' },
      { nom: 'Catalogue hors ligne', vers: '/hors-ligne' }, { nom: 'Mon compte', vers: '/mon-compte' },
      { nom: 'Mes favoris', vers: '/favoris' },
    ],
  },
  {
    titre: 'Bibou',
    liens: [
      { nom: 'Notre histoire', vers: '/notre-histoire' }, { nom: 'Conditions de vente', vers: '/conditions' },
      { nom: 'Confidentialité', vers: '/confidentialite' }, { nom: 'Mentions légales', vers: '/mentions-legales' },
    ],
  },
]
</script>

<template>
  <section class="conteneur plan">
    <EnteteListe titre="Plan du site" description="Toutes les pages de la boutique." />
    <div class="groupes">
      <nav v-if="rayons?.length" aria-label="Rayons">
        <h2>Rayons</h2>
        <ul><li v-for="r in rayons" :key="r.slug"><NuxtLink :to="`/rayons/${r.slug}`">{{ r.nom }}</NuxtLink></li></ul>
      </nav>
      <nav v-for="g in GROUPES" :key="g.titre" :aria-label="g.titre">
        <h2>{{ g.titre }}</h2>
        <ul><li v-for="l in g.liens" :key="l.vers"><NuxtLink :to="l.vers">{{ l.nom }}</NuxtLink></li></ul>
      </nav>
      <nav v-if="outilsOuverts" aria-label="Créer">
        <h2>Créer</h2>
        <ul>
          <li><a :href="OUTIL_PAPETERIE">Créer ma papeterie</a></li>
          <li><a :href="OUTIL_MOCKUPS">Voir mon nom sur la blouse</a></li>
        </ul>
      </nav>
    </div>
  </section>
</template>

<style scoped>
.groupes { display: grid; gap: 24px; margin-top: 20px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); }
.groupes h2 { font-size: 1.1rem; margin: 0 0 8px; }
.groupes ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.groupes a { display: inline-block; padding: 4px 0; }
</style>
