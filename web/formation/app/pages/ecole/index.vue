<script setup lang="ts">
import type { Ecole } from '~/types/formation'

// La personne désignée par une école abonnée : ses classes, en lecture seule.
useSeoMeta({ title: 'Suivi de mon école', robots: 'noindex' })
const { appeler } = useApiFormation()
const ecoles = ref<Ecole[]>([])
const code = ref('')
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  ecoles.value = await appeler<Ecole[]>('/api/v1/ecole')
})
const entrer = () => agir(async () => {
  await appeler('/api/v1/ecole', { method: 'POST', body: { code: code.value } })
  code.value = ''
  return 'Vous suivez maintenant cette école.'
})
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="ouvrir">
      <h1>Suivi de mon école</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <article v-for="e in ecoles" :key="e.id" class="carte bloc">
        <h2>{{ e.ecole }}</h2>
        <p class="aide">{{ e.places_prises }} places prises sur {{ e.places }} · abonnement {{ e.en_cours ? 'jusqu\'au' : 'terminé le' }} {{ formaterDate(e.fin) }}</p>
        <p v-if="!e.en_cours" class="alerte alerte-info">Les classes sont en pause. Rien n'est effacé : elles reprennent si l'abonnement est renouvelé.</p>
        <p v-else-if="!e.promotions.length">L'équipe n'a pas encore rattaché de classe.</p>
        <ul v-else class="classes">
          <li v-for="p in e.promotions" :key="p.id">
            <span><strong>{{ nomPromotion(p) }}</strong><br><span class="aide">{{ compter(p.acceptes, 'étudiant') }}</span></span>
            <NuxtLink :to="`/ecole/${p.id}`" class="bouton bouton-secondaire" :aria-label="`Progression : ${nomPromotion(p)}`">Progression</NuxtLink>
          </li>
        </ul>
      </article>
      <form v-if="charge" class="carte bloc" @submit.prevent="entrer">
        <h2>{{ ecoles.length ? 'Ajouter une école' : 'Entrer le code de votre école' }}</h2>
        <div class="champ">
          <label for="code">Code de l'école</label>
          <input id="code" v-model="code" class="code" autocomplete="off" autocapitalize="characters" required minlength="4" maxlength="20">
          <span class="aide">L'équipe de Yasal Santé le remet à la personne désignée par l'école. Il ne sert qu'une fois. Ce n'est pas le code d'une classe.</span>
        </div>
        <button type="submit" class="bouton" :disabled="envoi">Suivre cette école</button>
      </form>
    </AccesCompte>
  </section>
</template>

<style scoped>
.code { text-transform: uppercase; letter-spacing: 0.12em; font-weight: 650; }
.classes { list-style: none; margin: 0; padding: 0; }
.classes li { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px; padding: 10px 0; border-top: 1px solid var(--bordure); }
</style>
