<script setup lang="ts">
import type { CampagneResume } from '~/types/campagnes'

useSeoMeta({ title: 'Campagnes', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { moi, quandPret, pilote } = useMoi()
const campagnes = ref<CampagneResume[] | null>(null)
const erreur = ref('')
const peutOuvrir = computed(() => pilote.value && !!moi.value?.toutes_campagnes)
const route = useRoute()
// Deux listes : celles sur lesquelles on travaille, et les archives (clôturées ou archivées).
const archives = computed(() => route.query.vue === 'archives')
const actives = computed(() => (campagnes.value ?? []).filter(c => !estArchivee(c)))
const rangees = computed(() => (campagnes.value ?? []).filter(estArchivee))
const affichees = computed(() => archives.value ? rangees.value : actives.value)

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
        <h1>{{ archives ? 'Archives' : 'Campagnes' }}</h1>
        <NuxtLink v-if="peutOuvrir" to="/campagnes/nouvelle" class="bouton">Ouvrir une campagne</NuxtLink>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="$route.query.supprimee" class="alerte alerte-succes" role="status">La campagne {{ $route.query.supprimee }} est supprimée.</p>
      <nav class="onglets" aria-label="Listes des campagnes">
        <NuxtLink to="/campagnes" :aria-current="archives ? undefined : 'page'" :class="{ actif: !archives }">En cours et à venir ({{ campagnes ? actives.length : '…' }})</NuxtLink>
        <NuxtLink :to="{ path: '/campagnes', query: { vue: 'archives' } }" :aria-current="archives ? 'page' : undefined" :class="{ actif: archives }">Archives ({{ campagnes ? rangees.length : '…' }})</NuxtLink>
      </nav>
      <p v-if="archives" class="aide">Les campagnes clôturées ou archivées se rangent ici d'elles-mêmes. Leur bilan et leur rapport restent consultables.</p>
      <p v-if="campagnes && archives && !rangees.length" class="aide">Aucune campagne clôturée ou archivée.</p>
      <p v-if="campagnes && !archives && !actives.length" class="aide">
        Aucune campagne en cours ou à venir<template v-if="rangees.length"> : les autres sont dans les archives</template>.
        <template v-if="peutOuvrir">Ouvrez-en une : elle commence en brouillon, rien n'est visible des bénévoles avant son lancement.</template>
      </p>
      <div class="liste-cartes">
        <NuxtLink v-for="c in affichees" :key="c.reference" :to="`/campagnes/${c.reference}`" class="carte ligne lien-carte">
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
.onglets { display: flex; flex-wrap: wrap; gap: 6px 18px; margin: 4px 0 14px; border-bottom: 1px solid var(--bordure); }
.onglets a { padding: 8px 2px; text-decoration: none; color: var(--texte-doux, var(--texte)); border-bottom: 3px solid transparent; }
.onglets a.actif { color: var(--texte); font-weight: 600; border-bottom-color: var(--primaire); }
</style>
