<script setup lang="ts">
import type { Expose } from '~/types/formation'

useSeoMeta({ title: 'Exposés', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const exposes = ref<Expose[]>([])
const { erreur, charge, ouvrir } = useActions(async () => {
  exposes.value = await appeler<Expose[]>(`/api/v1/promotions/${id}/exposes`)
})
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="ouvrir">
      <h1>Exposés</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-else-if="!charge" class="aide" role="status">Chargement…</p>
      <p v-else-if="!exposes.length">Aucun exposé prévu pour le moment.</p>
      <article v-for="e in exposes" :key="e.id" class="carte bloc">
        <span v-if="e.est_orateur" class="pastille pastille-accent">Vous présentez</span>
        <h2>{{ e.titre }}</h2>
        <p class="aide">{{ formaterDateHeure(e.prevu_le) }}<template v-if="e.lieu"> · {{ e.lieu }}</template></p>
        <p v-if="e.orateurs.length">Présenté par {{ e.orateurs.map(o => o.pseudonyme).join(', ') }}</p>
        <p v-if="e.consigne" class="texte">{{ e.consigne }}</p>
        <a v-if="e.support" :href="e.support" target="_blank" rel="noopener" class="bouton bouton-secondaire">Ouvrir le support</a>
        <div v-if="e.note !== null || e.appreciation" class="alerte alerte-info">
          <strong v-if="e.note !== null">Votre note : {{ surVingt(e.note) }}</strong>
          <p v-if="e.appreciation" class="texte">{{ e.appreciation }}</p>
        </div>
      </article>
      <p><NuxtLink to="/espace">Retour à mon espace</NuxtLink></p>
    </AccesCompte>
  </section>
</template>

<style scoped>
.carte h2 { margin: 0; }
.carte p { margin: 4px 0 10px; }
.texte { white-space: pre-line; }
.alerte-info { margin: 12px 0 0; }
.alerte-info p { margin: 4px 0 0; }
</style>
