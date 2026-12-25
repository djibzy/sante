<script setup lang="ts">
import type { Evenement } from '~/types/campagnes'

// Le programme : webinaires, exposés et lives, en deux espaces, sensibilisation et formation.
useSeoMeta({ title: 'Les événements', description: 'Webinaires, exposés et lives de sensibilisation et de formation : inscrivez-vous et participez.' })
const { evenements, erreur, mesInscriptions } = useEvenements()
const { choisis, recherche, trouves, groupes, nombre, effacer } = useFiltres<Evenement>(
  () => evenements.value ?? [],
  [
    { cle: 'espace', titre: 'Espace', valeurs: e => [{ cle: e.espace, nom: e.libelle_espace }], ordre: Object.keys(ESPACES_EVENEMENT) },
    { cle: 'genre', titre: 'Genre', valeurs: e => [{ cle: e.genre, nom: e.libelle_genre }], ordre: Object.keys(GENRES_EVENEMENT) },
    { cle: 'etat', titre: 'Disponibilité', valeurs: e => [{ cle: e.etat, nom: ETATS_EVENEMENT.find(x => x.cle === e.etat)!.nom }], ordre: ETATS_EVENEMENT.map(x => x.cle) },
    { cle: 'campagne', titre: 'Campagne', valeurs: e => [{ cle: e.campagne, nom: e.nom_campagne }] },
  ],
  e => [e.titre, e.nom_campagne, e.intervenant, e.partenaires, e.lieu, e.libelle_genre, e.libelle_espace],
)
const espaces = computed(() => (Object.keys(ESPACES_EVENEMENT) as Evenement['espace'][])
  .map(cle => ({ cle, ...ESPACES_EVENEMENT[cle], evenements: trouves.value.filter(e => e.espace === cle) }))
  .filter(e => e.evenements.length))
</script>

<template>
  <PageCatalogue
    v-model:recherche="recherche" v-model:choisis="choisis" titre="Les événements" exemple="Chercher un webinaire, un exposé" :unite="['événement', 'événements']" masculin
    :groupes="groupes" :total="trouves.length" :nombre="nombre" :pret="!!evenements" :erreur="erreur" @effacer="effacer"
  >
    <MesEvenements :evenements="mesInscriptions" />
    <section v-for="e in espaces" :key="e.cle" class="espace" :aria-labelledby="`t-${e.cle}`">
      <h2 :id="`t-${e.cle}`">{{ e.nom }}</h2>
      <p class="aide">{{ e.aide }}</p>
      <div class="cartes-images">
        <CarteEvenement v-for="x in e.evenements" :key="x.id" :evenement="x" niveau="h3" />
      </div>
    </section>
  </PageCatalogue>
</template>

<style scoped>
.espace { margin-bottom: 26px; }
.espace h2 { margin: 0; font-size: 1.25rem; }
.espace .aide { margin: 0 0 10px; }
</style>
