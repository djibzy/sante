<script setup lang="ts">
import type { Resultat } from '~/types/formation'

useSeoMeta({ title: 'Correction', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const resultat = ref<Resultat | null>(null)
const erreur = ref('')

async function charger() {
  try {
    resultat.value = await appeler<Resultat>(`/api/v1/series/${id}/resultat`)
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="charger">
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-else-if="!resultat" class="aide" role="status">Chargement…</p>
      <template v-else>
        <h1>{{ resultat.serie.titre }}</h1>
        <p class="note">Votre note : <strong>{{ resultat.score }} sur {{ resultat.total }}</strong></p>
        <article v-for="c in resultat.corrections" :key="c.question_id" class="carte bloc">
          <CorrectionQuestion :correction="c" />
        </article>
        <div v-if="resultat.retirees.length" class="carte bloc">
          <h2>{{ resultat.retirees.length > 1 ? 'Questions retirées' : 'Question retirée' }}</h2>
          <p>{{ resultat.retirees.length > 1 ? 'Elles contenaient une erreur et ne comptent plus' : 'Elle contenait une erreur et ne compte plus' }} dans votre note.</p>
          <ul><li v-for="r in resultat.retirees" :key="r.enonce">{{ r.enonce }} <span class="aide">Pourquoi : {{ r.motif_retrait }}</span></li></ul>
        </div>
        <p v-if="resultat.corrections.length < resultat.total" class="aide">Les questions que vous n'avez pas ouvertes comptent comme fausses.</p>
      </template>
      <NuxtLink to="/espace" class="bouton">Retour à mon espace</NuxtLink>
    </AccesCompte>
  </section>
</template>

<style scoped>
.note { font-size: 1.15rem; }
</style>
