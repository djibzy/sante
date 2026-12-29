<script setup lang="ts">
import type { CampagneCatalogue } from '~/types/campagnes'

// Le catalogue des campagnes, ouvert à tous : peu nombreuses, chacune avec ses missions.
useSeoMeta({ title: 'Les campagnes', description: 'Les campagnes de sensibilisation en cours et à venir, et les missions que chacune propose.' })
const { catalogue, erreur, partenaire } = useCatalogue()
const { choisis, recherche, trouves, groupes, nombre, effacer } = useFiltres<CampagneCatalogue>(
  () => catalogue.value?.campagnes ?? [],
  [
    { cle: 'etat', titre: 'Disponibilité', valeurs: c => [{ cle: c.etat, nom: c.etat === 'en_cours' ? 'En cours' : 'À venir' }], ordre: ['en_cours', 'a_venir'] },
    { cle: 'type', titre: 'Missions proposées', valeurs: c => c.types.map(t => ({ cle: t.type, nom: t.libelle_type })), ordre: Object.keys(TYPES_MISSION) },
    { cle: 'theme', titre: 'Thème', valeurs: c => [{ cle: c.theme, nom: c.theme }] },
    { cle: 'organisateur', titre: 'Organisateur', valeurs: c => [{ cle: c.organisateur, nom: c.organisateur }] },
    { cle: 'commune', titre: 'Commune', valeurs: c => [{ cle: c.commune, nom: c.commune }] },
  ],
  c => [c.nom, c.theme, c.organisateur, c.commune, c.region, c.objectif],
)
</script>

<template>
  <PageCatalogue
    v-model:recherche="recherche" v-model:choisis="choisis" titre="Les campagnes" exemple="Chercher une campagne" :unite="['campagne', 'campagnes']"
    :groupes="groupes" :total="trouves.length" :nombre="nombre" :pret="!!catalogue" :erreur="erreur" @effacer="effacer"
  >
    <div class="cartes-images">
      <CarteCampagneOuverte v-for="c in trouves" :key="c.reference" :campagne="c" />
    </div>
    <p v-if="partenaire"><NuxtLink to="/partenaire/proposer" class="bouton bouton-secondaire">Proposer une campagne</NuxtLink></p>
  </PageCatalogue>
</template>
