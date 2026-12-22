<script setup lang="ts">
import type { Bilan, CentreEquipe } from '~/types/annuaire'

// La file de l'équipe : une erreur signalée d'abord, puis les fiches jamais vérifiées, puis les
// plus anciennes.
useSeoMeta({ title: 'Fiches à vérifier', robots: 'noindex' })
const { appeler } = useApiAnnuaire()
const { nomCommune } = await useReferentiel()
const file = ref<CentreEquipe[]>([])
const bilan = ref<Bilan>()
const { erreur, charge, ouvrir } = useActions(async () => {
  [file.value, bilan.value] = await Promise.all([
    appeler<CentreEquipe[]>('/api/v1/equipe/centres', { query: { a_verifier: true } }),
    appeler<Bilan>('/api/v1/equipe/bilan'),
  ])
})
</script>

<template>
  <section class="conteneur etroit ecran">
    <AccesEquipe @pret="ouvrir">
      <OngletsEquipe />
      <h1>Fiches à vérifier</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <template v-if="charge && bilan">
        <dl class="chiffres">
          <div><dd class="chiffre">{{ bilan.a_verifier }}</dd><dt>à vérifier</dt></div>
          <div><dd class="chiffre">{{ bilan.verifies_recemment }}</dd><dt>vérifiés depuis moins de 3 mois</dt></div>
          <div><dd class="chiffre">{{ bilan.en_ligne }}</dd><dt>en ligne</dt></div>
        </dl>
        <ListeFiches v-if="file.length" :fiches="file" :nom-commune="nomCommune" />
        <div v-else class="carte bloc">
          <p>Tout est à jour.</p>
          <NuxtLink to="/equipe/ajouter" class="bouton">Ajouter un centre</NuxtLink>
        </div>
      </template>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.chiffres { display: flex; flex-wrap: wrap; gap: 16px 36px; margin: 0 0 24px; }
.chiffres div { display: flex; flex-direction: column; }
dd { margin: 0; font-size: 2.5rem; line-height: 1.1; }
</style>
