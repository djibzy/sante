<script setup lang="ts">
import type { ProgressionEtudiant } from '~/types/formation'

useSeoMeta({ title: 'Progression de la classe', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler, telecharger } = useApiFormation()
const chemin = `/api/v1/ecole/promotions/${id}/progression`
const lignes = ref<ProgressionEtudiant[]>([])
const { erreur, envoi, charge, agir, ouvrir } = useActions(async () => {
  lignes.value = await appeler<ProgressionEtudiant[]>(chemin)
})
const exporter = () => agir(() => telecharger(`${chemin}.csv`, 'progression.csv'))
</script>

<template>
  <section class="conteneur">
    <AccesCompte @pret="ouvrir">
      <p><NuxtLink to="/ecole">Retour à mon école</NuxtLink></p>
      <div class="entete-page">
        <h1>Progression de la classe</h1>
        <button v-if="lignes.length" type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="exporter">Télécharger pour Excel</button>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="charge && !lignes.length">Aucun étudiant accepté pour le moment.</p>
      <TableauProgression v-if="lignes.length" :lignes="lignes" />
    </AccesCompte>
  </section>
</template>
