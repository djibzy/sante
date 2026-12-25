<script setup lang="ts">
import type { CentreEquipe } from '~/types/annuaire'

// Une fiche s'ajoute en brouillon ; l'écran suivant sert à la vérifier et à la mettre en ligne.
useSeoMeta({ title: 'Ajouter un centre', robots: 'noindex' })
const { appeler } = useApiAnnuaire()
const fiche = ref(ficheVide())
const erreur = ref('')
const envoi = ref(false)

async function ajouter() {
  erreur.value = erreurDeSaisie(fiche.value)
  if (erreur.value) return
  envoi.value = true
  try {
    const cree = await appeler<CentreEquipe>('/api/v1/equipe/centres', { method: 'POST', body: { ...fiche.value } })
    await navigateTo(`/equipe/centre/${cree.id}`)
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="conteneur etroit ecran">
    <AccesEquipe>
      <OngletsEquipe />
      <h1>Ajouter un centre</h1>
      <p>Écrivez ce que vous savez. Le public ne voit rien avant la vérification. <NuxtLink to="/equipe/importer">J'ai une liste (Excel)</NuxtLink></p>
      <form class="carte bloc" @submit.prevent="ajouter">
        <ChampsFiche v-model:fiche="fiche" />
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <button type="submit" class="bouton" :disabled="envoi">Ajouter, puis vérifier</button>
      </form>
    </AccesEquipe>
  </section>
</template>
