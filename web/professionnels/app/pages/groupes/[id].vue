<script setup lang="ts">
import type { MesGroupes } from '~/types/professionnels'

useSeoMeta({ title: 'Groupe anonyme', robots: 'noindex' })
const { appeler } = useApiProfessionnels()
const route = useRoute()
const etat = ref<MesGroupes | null>(null)
const groupe = computed(() => etat.value?.groupes.find(g => g.id === route.params.id))
const { erreur, ouvrir } = useActions(async () => {
  etat.value = await appeler<MesGroupes>('/api/v1/groupes')
})
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="ouvrir">
      <p><NuxtLink to="/groupes">Tous les groupes</NuxtLink></p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <template v-if="etat && groupe">
        <h1>{{ groupe.nom }}</h1>
        <p v-if="groupe.description">{{ groupe.description }}</p>
        <p v-if="groupe.statut === 'ferme'" class="alerte alerte-info">Ce groupe est fermé : il se lit encore, mais on n'y écrit plus.</p>
        <p v-else-if="etat.exclu" class="alerte alerte-info">Vous pouvez lire ce groupe, pas y écrire.</p>
        <FilGroupe :groupe="groupe" :etat="etat" />
      </template>
      <h1 v-else-if="etat">Ce groupe n'existe pas</h1>
      <p v-else-if="!erreur" class="aide" role="status">Chargement…</p>
    </AccesCompte>
  </section>
</template>
