<script setup lang="ts">
import type { Annonce, TypeAnnonce } from '~/types/professionnels'

useSeoMeta({ title: 'Emplois et formations', robots: 'noindex' })
const route = useRoute()
const { appeler } = useApiProfessionnels()
const type = computed<TypeAnnonce>(() => (route.query.type === 'formation' ? 'formation' : 'emploi'))
const annonces = ref<Annonce[]>([])
const { erreur, charge, ouvrir } = useActions(async () => {
  annonces.value = await appeler<Annonce[]>('/api/v1/annonces', { query: { type: type.value } })
})
watch(type, () => {
  charge.value = false
  annonces.value = []
  void ouvrir()
})
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="ouvrir">
      <div class="entete-page">
        <h1>{{ type === 'emploi' ? 'Offres d\'emploi' : 'Formations continues' }}</h1>
        <NuxtLink to="/proposer" class="bouton bouton-secondaire">Proposer une annonce</NuxtLink>
      </div>
      <div class="onglets" role="group" aria-label="Type d'annonce">
        <button type="button" :aria-pressed="type === 'emploi'" @click="navigateTo('/annonces?type=emploi')">Emplois</button>
        <button type="button" :aria-pressed="type === 'formation'" @click="navigateTo('/annonces?type=formation')">Formations</button>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-else-if="!charge" class="aide" role="status">Chargement…</p>
      <p v-else-if="!annonces.length">Rien pour le moment. Activez les alertes dans <NuxtLink to="/espace">votre fiche</NuxtLink> pour être prévenu.</p>
      <CarteAnnonce v-for="a in annonces" :key="a.id" :annonce="a" />
      <p v-if="annonces.length" class="aide">Yasal Santé relaie ces annonces sans être l'employeur. Ne payez jamais pour postuler à un emploi.</p>
    </AccesCompte>
  </section>
</template>
