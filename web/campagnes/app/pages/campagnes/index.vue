<script setup lang="ts">
import type { CampagneResume } from '~/types/campagnes'

useSeoMeta({ title: 'Campagnes', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { moi, quandPret, pilote } = useMoi()
const campagnes = ref<CampagneResume[] | null>(null)
const erreur = ref('')
const peutOuvrir = computed(() => pilote.value && !!moi.value?.toutes_campagnes)

quandPret(async () => {
  try {
    campagnes.value = await appeler<CampagneResume[]>('/api/v1/campagnes')
  } catch (e) {
    erreur.value = messageApi(e)
  }
}, COORDINATION)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <div class="entete-page">
        <h1>Campagnes</h1>
        <NuxtLink v-if="peutOuvrir" to="/campagnes/nouvelle" class="bouton">Ouvrir une campagne</NuxtLink>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="$route.query.supprimee" class="alerte alerte-succes" role="status">La campagne {{ $route.query.supprimee }} est supprimée.</p>
      <p v-if="campagnes && !campagnes.length" class="aide">
        Aucune campagne dans votre périmètre.
        <template v-if="peutOuvrir">Ouvrez la première : elle commence en brouillon, rien n'est visible des bénévoles avant son lancement.</template>
      </p>
      <div class="liste-cartes">
        <NuxtLink v-for="c in campagnes ?? []" :key="c.reference" :to="`/campagnes/${c.reference}`" class="carte ligne lien-carte">
          <header>
            <h2>{{ c.nom }}</h2>
            <span class="pastille" :class="{ 'pastille-succes': c.cycle === 'en_cours', 'pastille-accent': c.cycle === 'pret', 'pastille-attente': !['en_cours', 'pret'].includes(c.cycle) }">{{ c.libelle_cycle }}</span>
          </header>
          <p v-if="c.theme">{{ c.theme }}</p>
          <p class="aide">
            {{ c.reference }} · {{ periode(c.debut_le, c.fin_le) }}<template v-if="c.commune"> · {{ c.commune }}</template> ·
            {{ c.mode === 'mixte' ? 'terrain et digital' : c.mode === 'physique' ? 'terrain' : 'digital' }}
          </p>
        </NuxtLink>
      </div>
    </AccesRole>
  </section>
</template>

<style scoped>
.lien-carte { text-decoration: none; color: var(--texte); }
.lien-carte:hover { border-color: var(--primaire); }
</style>
