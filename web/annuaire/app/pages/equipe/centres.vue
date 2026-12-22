<script setup lang="ts">
import type { CentreEquipe } from '~/types/annuaire'

useSeoMeta({ title: 'Toutes les fiches', robots: 'noindex' })
const { appeler } = useApiAnnuaire()
const { nomCommune } = await useReferentiel()
const texte = ref('')
const fiches = ref<CentreEquipe[]>([])
const { erreur, charge, envoi, ouvrir } = useActions(async () => {
  fiches.value = await appeler<CentreEquipe[]>('/api/v1/equipe/centres', { query: { q: texte.value.trim() } })
})
</script>

<template>
  <section class="conteneur etroit ecran">
    <AccesEquipe @pret="ouvrir">
      <OngletsEquipe />
      <h1>Toutes les fiches</h1>
      <form class="cherche" role="search" @submit.prevent="ouvrir">
        <div class="champ"><label for="q">Nom, quartier ou service</label><input id="q" v-model="texte" type="search" maxlength="100"></div>
        <button type="submit" class="bouton" :disabled="envoi">Chercher</button>
      </form>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <template v-if="charge">
        <ListeFiches v-if="fiches.length" :fiches="fiches" :nom-commune="nomCommune" />
        <p v-else>Aucune fiche ne correspond.</p>
      </template>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.cherche { display: flex; align-items: end; gap: 10px; margin-bottom: 18px; }
.cherche .champ { flex: 1; margin: 0; }
</style>
