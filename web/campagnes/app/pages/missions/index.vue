<script setup lang="ts">
import type { MissionCatalogue } from '~/types/campagnes'

// Le catalogue des missions de toutes les campagnes, ouvert à tous.
useSeoMeta({ title: 'Les missions', description: 'Sur le terrain ou en ligne : trouvez une mission de sensibilisation et inscrivez-vous.' })
const { catalogue, erreur } = useCatalogue()
const { choisis, recherche, trouves, groupes, nombre, effacer } = useFiltres<MissionCatalogue>(
  () => catalogue.value?.missions ?? [],
  [
    { cle: 'etat', titre: 'Disponibilité', valeurs: m => [{ cle: m.etat, nom: ETATS_MISSION.find(e => e.cle === m.etat)!.nom }], ordre: ETATS_MISSION.map(e => e.cle) },
    { cle: 'famille', titre: 'Où', valeurs: m => [{ cle: m.famille, nom: m.libelle_famille }], ordre: ['terrain', 'en_ligne'] },
    { cle: 'type', titre: 'Type de mission', valeurs: m => [{ cle: m.type, nom: m.libelle_type }], ordre: Object.keys(TYPES_MISSION) },
    { cle: 'campagne', titre: 'Campagne', valeurs: m => [{ cle: m.campagne, nom: m.nom_campagne }] },
    { cle: 'commune', titre: 'Commune', valeurs: m => m.famille === 'terrain' ? [{ cle: m.commune, nom: m.commune }] : [] },
  ],
  m => [m.titre, m.nom_campagne, m.theme, m.libelle_type, m.commune, m.lieu, ...m.reseaux],
)
// Comme un catalogue de cours : 21 cartes, puis la suite.
const PAS = 21
const montrees = ref(PAS)
watch(trouves, () => { montrees.value = PAS })
</script>

<template>
  <PageCatalogue
    v-model:recherche="recherche" v-model:choisis="choisis" titre="Les missions" exemple="Chercher une mission" :unite="['mission', 'missions']"
    :groupes="groupes" :total="trouves.length" :nombre="nombre" :pret="!!catalogue" :erreur="erreur" @effacer="effacer"
  >
    <div class="cartes-images">
      <CarteMission v-for="m in trouves.slice(0, montrees)" :key="m.id" :mission="m" />
    </div>
    <p v-if="trouves.length > montrees"><button type="button" class="bouton bouton-secondaire" @click="montrees += PAS">Voir plus de missions</button></p>
  </PageCatalogue>
</template>
