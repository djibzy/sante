<script setup lang="ts">
import type { Notice } from '~/types/professionnels'

useSeoMeta({ title: 'Emplois, formations et échanges' })
const { utilisateur } = useSession()
const { data: notice } = await useCatalogueFetch<Notice>('/api/v1/notice')
const offres = computed(() => notice.value?.offres_en_cours ?? 0)
</script>

<template>
  <section class="conteneur etroit">
    <h1>L'espace des professionnels de santé</h1>
    <p class="accroche">Des offres d'emploi, des formations continues et un canal privé, entre professionnels dont le diplôme est vérifié.</p>
    <p v-if="offres" class="offres"><strong>{{ offres }} offre{{ offres > 1 ? 's' : '' }} d'emploi en ce moment</strong>, à lire dans votre espace.</p>
    <div class="boutons">
      <NuxtLink v-if="utilisateur" to="/espace" class="bouton">Ouvrir mon espace</NuxtLink>
      <template v-else>
        <NuxtLink to="/inscription" class="bouton">Créer mon compte</NuxtLink>
        <NuxtLink to="/connexion" class="bouton bouton-secondaire">J'ai déjà un compte</NuxtLink>
      </template>
    </div>
    <p><NuxtLink to="/formations">Voir le catalogue des formations, sans compte</NuxtLink></p>
    <h2>Comment ça marche</h2>
    <ol class="etapes">
      <li><strong>Photographiez votre diplôme.</strong> Indiquez aussi votre métier et votre lieu de travail.</li>
      <li><strong>Un modérateur le vérifie.</strong> Lui seul voit la photo, et chaque ouverture est notée.</li>
      <li><strong>Votre espace s'ouvre.</strong> Vous lisez les annonces, vous en proposez, et vous échangez avec vos confrères et consœurs.</li>
    </ol>
    <p class="aide"><NuxtLink to="/confidentialite">Ce que devient la photo de votre diplôme</NuxtLink></p>
    <h2>Vous recrutez ?</h2>
    <ul>
      <li v-if="notice?.employeurs_ouverts"><NuxtLink to="/employeurs">Déposer une offre d'emploi</NuxtLink>, sans diplôme</li>
      <li><NuxtLink to="/verifier">Vérifier l'identifiant d'un candidat</NuxtLink></li>
    </ul>
  </section>
</template>

<style scoped>
.accroche { font-size: 1.15rem; max-width: 34em; }
.offres { padding-left: 14px; border-left: 5px solid var(--or-du-mali); font-size: 1.05rem; }
.etapes { padding-left: 1.3em; display: grid; gap: 10px; }
</style>
