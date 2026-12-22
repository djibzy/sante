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
// Le lieu et le contrat sont écrits librement : les choix sont ceux des annonces affichées.
const lieu = ref('')
const contrat = ref('')
const choix = (cle: 'lieu' | 'contrat') => {
  const vus = new Map(annonces.value.map(a => a[cle].trim()).filter(Boolean).map(v => [v.toLowerCase(), v]))
  return [...vus.values()].sort((a, b) => a.localeCompare(b, 'fr'))
}
const lieux = computed(() => choix('lieu'))
const contrats = computed(() => choix('contrat'))
const pareil = (valeur: string, filtre: string) => !filtre || valeur.trim().toLowerCase() === filtre.toLowerCase()
const affichees = computed(() => annonces.value.filter(a => pareil(a.lieu, lieu.value) && pareil(a.contrat, contrat.value)))
watch(type, () => {
  lieu.value = contrat.value = ''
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
      <div v-if="lieux.length > 1 || contrats.length > 1" class="grille-champs">
        <div v-if="lieux.length > 1" class="champ">
          <label for="filtre-lieu">Lieu</label>
          <select id="filtre-lieu" v-model="lieu"><option value="">Tous les lieux</option><option v-for="l in lieux" :key="l">{{ l }}</option></select>
        </div>
        <div v-if="contrats.length > 1" class="champ">
          <label for="filtre-contrat">Contrat</label>
          <select id="filtre-contrat" v-model="contrat"><option value="">Tous les contrats</option><option v-for="k in contrats" :key="k">{{ k }}</option></select>
        </div>
      </div>
      <p v-if="annonces.length && !affichees.length" role="status">Aucune annonce avec ces choix. <button type="button" class="bouton bouton-discret" @click="lieu = contrat = ''">Tout voir</button></p>
      <CarteAnnonce v-for="a in affichees" :key="a.id" :annonce="a" />
      <p v-if="type === 'formation'"><NuxtLink to="/formations">Voir aussi le catalogue public</NuxtLink></p>
      <p v-if="annonces.length" class="aide">Yasal Santé relaie ces annonces sans être l'employeur. Ne payez jamais pour postuler à un emploi.</p>
    </AccesCompte>
  </section>
</template>
