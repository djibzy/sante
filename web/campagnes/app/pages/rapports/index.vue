<script setup lang="ts">
import type { RapportPublic } from '~/types/campagnes'

// Les rapports publiés : ce qui s'est passé dans les campagnes, pour s'en servir ailleurs.
useSeoMeta({ title: 'Les rapports', description: 'Ce que les campagnes de sensibilisation ont donné, ce qu\'elles ont appris et ce que vous pouvez reprendre.' })
const { appeler } = useApiCampagnes()
const rapports = ref<RapportPublic[] | null>(null)
const erreur = ref('')
onMounted(async () => {
  try {
    rapports.value = await appeler<RapportPublic[]>('/api/v1/rapports')
  } catch (e) {
    erreur.value = messageApi(e)
  }
})
const { choisis, recherche, trouves, groupes, nombre, effacer } = useFiltres<RapportPublic>(
  () => rapports.value ?? [],
  [
    { cle: 'theme', titre: 'Thème', valeurs: r => [{ cle: r.theme, nom: r.theme }] },
    { cle: 'organisateur', titre: 'Organisateur', valeurs: r => [{ cle: r.organisateur, nom: r.organisateur }] },
    { cle: 'commune', titre: 'Commune', valeurs: r => [{ cle: r.commune, nom: r.commune }] },
  ],
  r => [r.titre, r.nom_campagne, r.theme, r.organisateur, r.commune, r.recit, r.appris, r.reutiliser],
)
</script>

<template>
  <PageCatalogue
    v-model:recherche="recherche" v-model:choisis="choisis" titre="Les rapports" exemple="Chercher un rapport" :unite="['rapport', 'rapports']" masculin
    :groupes="groupes" :total="trouves.length" :nombre="nombre" :pret="!!rapports" :erreur="erreur" @effacer="effacer"
  >
    <div class="cartes-images">
      <CarteRapport v-for="r in trouves" :key="r.campagne" :rapport="r" />
    </div>
  </PageCatalogue>
</template>
