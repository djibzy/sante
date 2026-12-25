<script setup lang="ts">
import type { PageCollectes } from '~/types/prestations'

// Tous les bons : chercher un numéro ou une structure, retrouver les pièces manquantes à régler.
useSeoMeta({ title: 'Bons de collecte', robots: 'noindex' })
const PAR_PAGE = 20
const route = useRoute()
const router = useRouter()
const { appeler } = useApiPrestations()
const { verifie, estGestionnaire } = useEquipe()
const texte = (nom: string) => (typeof route.query[nom] === 'string' ? route.query[nom] as string : '')
const recherche = ref(texte('q'))
const aRegler = computed(() => texte('a_regler') === 'oui')
const contrat = computed(() => texte('contrat'))
const page = computed(() => Math.max(1, Number(texte('page')) || 1))
const resultats = ref<PageCollectes | null>(null)
const erreur = ref('')
const pages = computed(() => Math.max(1, Math.ceil((resultats.value?.total ?? 0) / PAR_PAGE)))

async function charger() {
  if (!estGestionnaire.value) return
  recherche.value = texte('q')
  try {
    resultats.value = await appeler<PageCollectes>('/api/v1/admin/collectes', {
      query: {
        q: texte('q') || undefined, a_regler: aRegler.value || undefined, contrat: contrat.value || undefined,
        page: page.value, par_page: PAR_PAGE,
      },
    })
    erreur.value = ''
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
const chercher = () => router.push({ query: { ...route.query, q: recherche.value.trim() || undefined, page: undefined } })
watch([verifie, () => route.fullPath], charger)
</script>

<template>
  <section class="conteneur">
    <AccesEquipe gestion>
      <div class="entete-page">
        <h1>Bons de collecte</h1>
        <span v-if="resultats" class="aide">{{ resultats.total }} bon{{ resultats.total > 1 ? 's' : '' }}</span>
      </div>
      <form class="recherche" role="search" @submit.prevent="chercher">
        <label for="q" class="visuellement-cache">Numéro du bon ou structure</label>
        <input id="q" v-model="recherche" type="search" placeholder="BC-1001, clinique…">
        <button type="submit" class="bouton bouton-secondaire">Chercher</button>
      </form>
      <nav class="onglets" aria-label="Filtrer les bons">
        <NuxtLink :to="{ query: { ...route.query, a_regler: undefined, page: undefined } }" :class="{ actif: !aRegler }">Tous</NuxtLink>
        <NuxtLink :to="{ query: { ...route.query, a_regler: 'oui', page: undefined } }" :class="{ actif: aRegler }">Pièces à régler</NuxtLink>
      </nav>
      <p v-if="contrat" class="aide">Contrat {{ contrat }}. <NuxtLink :to="{ query: { ...route.query, contrat: undefined, page: undefined } }">Voir tous les contrats</NuxtLink></p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="resultats && !resultats.elements.length" class="aide">Aucun bon ne correspond.</p>
      <div class="liste-cartes">
        <CarteCollecte v-for="c in resultats?.elements ?? []" :key="c.id" :collecte="c">
          <p v-if="c.pieces_a_regler"><span class="pastille pastille-danger">{{ c.pieces_a_regler }} à régler</span></p>
        </CarteCollecte>
      </div>
      <nav v-if="pages > 1" class="boutons pages" aria-label="Pages">
        <NuxtLink v-if="page > 1" :to="{ query: { ...route.query, page: page - 1 } }" class="bouton bouton-secondaire">Plus récents</NuxtLink>
        <span class="aide">Page {{ page }} sur {{ pages }}</span>
        <NuxtLink v-if="page < pages" :to="{ query: { ...route.query, page: page + 1 } }" class="bouton bouton-secondaire">Plus anciens</NuxtLink>
      </nav>
    </AccesEquipe>
  </section>
</template>

<style scoped>
.recherche { display: flex; gap: 8px; margin-bottom: 14px; max-width: 520px; }
.recherche input { flex: 1; min-width: 0; min-height: 46px; border: 1.5px solid var(--bordure); border-radius: 10px; padding: 0 0.8em; font: inherit; }
.pages { margin-top: 16px; }
</style>
