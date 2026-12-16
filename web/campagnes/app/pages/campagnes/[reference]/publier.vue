<script setup lang="ts">
import type { TableauDigital } from '~/types/campagnes'

// « Publier ou programmer », côté coordination : le formulaire en quatre étapes, avec les textes
// déjà validés et les réseaux de la dernière mission cochés d'avance.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Publier ou programmer', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const tableau = ref<TableauDigital | null>(null)
const erreur = ref('')

async function charger() {
  try {
    tableau.value = await appeler<TableauDigital>(`/api/v1/campagnes/${reference.value}/digital`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

const derniersReseaux = computed(() => {
  const derniere = [...(tableau.value?.plans ?? [])].reverse().find(p => p.statut !== 'brouillon')
  return derniere?.offres.map(o => `${o.reseau}|${o.format}`) ?? []
})

quandPret(() => Promise.all([chargerCampagne(), charger()]), PILOTAGE)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="PILOTAGE">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <h2>Publier ou programmer</h2>
      <p class="aide">Quatre étapes : le contenu, les réseaux, le moment (maintenant ou programmé), puis la vérification. Les textes déjà validés repartent sans nouvelle validation. <NuxtLink :to="`/campagnes/${reference}/programmation`">Retour à la programmation</NuxtLink></p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="campagne && !campagne.ouverte" class="alerte alerte-info" role="note">Cette campagne est clôturée : plus de nouvelle mission.</p>
      <FormulairePublication
        v-else-if="campagne && tableau" :reference="reference" :debut="campagne.debut_le" :fin="campagne.fin_le"
        :relecture="campagne.relecture_clinique_requise" :textes="tableau.contenus_valides ?? []"
        :reseaux-par-defaut="derniersReseaux" @publiee="charger"
      />
      <p v-else-if="!erreur" class="aide" role="status">Chargement…</p>
    </AccesRole>
  </section>
</template>
