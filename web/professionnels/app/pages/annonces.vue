<script setup lang="ts">
import type { Annonce, TypeAnnonce } from '~/types/professionnels'

useSeoMeta({ title: 'Emplois et formations', robots: 'noindex' })
const route = useRoute()
const { appeler } = useApiProfessionnels()
const type = computed<TypeAnnonce>(() => (route.query.type === 'formation' ? 'formation' : 'emploi'))
const gardees = computed(() => route.query.gardees === '1')
const titre = computed(() => (gardees.value ? 'Annonces gardées' : type.value === 'emploi' ? 'Offres d\'emploi' : 'Formations continues'))
const annonces = ref<Annonce[]>([])
const { erreur, charge, ouvrir } = useActions(async () => {
  annonces.value = gardees.value
    ? await appeler<Annonce[]>('/api/v1/annonces/gardees')
    : await appeler<Annonce[]>('/api/v1/annonces', { query: { type: type.value } })
})
const erreurGarde = ref('')
async function garder(a: Annonce) {
  erreurGarde.value = ''
  try {
    await appeler(`/api/v1/annonces/${a.id}/garde`, { method: a.gardee ? 'DELETE' : 'PUT' })
    a.gardee = !a.gardee
  } catch (e) {
    erreurGarde.value = messageErreur(e)
  }
}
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
watch([type, gardees], () => {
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
        <h1>{{ titre }}</h1>
        <NuxtLink to="/proposer" class="bouton bouton-secondaire">Proposer une annonce</NuxtLink>
      </div>
      <div class="onglets" role="group" aria-label="Type d'annonce">
        <button type="button" :aria-pressed="!gardees && type === 'emploi'" @click="navigateTo('/annonces?type=emploi')">Emplois</button>
        <button type="button" :aria-pressed="!gardees && type === 'formation'" @click="navigateTo('/annonces?type=formation')">Formations</button>
        <button type="button" :aria-pressed="gardees" @click="navigateTo('/annonces?gardees=1')">Gardées</button>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-else-if="!charge" class="aide" role="status">Chargement…</p>
      <p v-else-if="!annonces.length && gardees">Rien de gardé. Touchez « Garder » sous une annonce pour la retrouver ici.</p>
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
      <div v-if="erreurGarde" class="alerte alerte-erreur" role="alert">{{ erreurGarde }}</div>
      <CarteAnnonce v-for="a in affichees" :key="a.id" :annonce="a">
        <template v-if="gardees && (a.statut === 'pourvue' || estPassee(a))" #etat>
          <p><span class="pastille pastille-attente">{{ a.statut === 'pourvue' ? STATUTS_ANNONCE.pourvue : 'Terminée' }}</span></p>
        </template>
        <button type="button" class="bouton bouton-secondaire" :aria-pressed="a.gardee" @click="garder(a)">{{ a.gardee ? 'Gardée' : 'Garder' }}</button>
      </CarteAnnonce>
      <p v-if="!gardees && type === 'formation'"><NuxtLink to="/formations">Voir aussi le catalogue public</NuxtLink></p>
      <p v-if="annonces.length" class="aide">Yasal Santé relaie ces annonces sans être l'employeur. Ne payez jamais pour postuler à un emploi.</p>
    </AccesCompte>
  </section>
</template>
