<script setup lang="ts">
import type { Notice } from '~/types/professionnels'

// Où arrive un étudiant à la fin de ses études, depuis l'outil Formation. Aucune donnée ne le suit.
useSeoMeta({ title: 'Diplôme en poche', robots: 'noindex' })
const { data: notice } = await useCatalogueFetch<Notice>('/api/v1/notice')
const { utilisateur, attendre } = useSession()
// Page publique : rien d'autre ne retrouve la session d'une personne déjà connectée.
onMounted(attendre)
</script>

<template>
  <section class="conteneur etroit">
    <h1>Diplôme en poche ? Félicitations</h1>
    <p class="accroche">Le compte que vous utilisez dans Formation marche aussi ici. Faites vérifier votre diplôme, et votre espace professionnel s'ouvre.</p>
    <ul>
      <li>Les offres d'emploi de votre métier, avec une alerte si vous le voulez.</li>
      <li>Une carte professionnelle qu'un employeur peut vérifier.</li>
      <li>Un canal pour poser vos questions à des confrères et consœurs.</li>
    </ul>
    <p v-if="notice && !notice.depots_ouverts" class="alerte alerte-info" role="status">Les demandes ne sont pas encore ouvertes. Gardez votre diplôme sous la main et revenez bientôt.</p>
    <div v-else class="boutons">
      <NuxtLink v-if="utilisateur" to="/demande" class="bouton">Envoyer mon diplôme</NuxtLink>
      <NuxtLink v-else :to="{ path: '/connexion', query: { retour: '/demande' } }" class="bouton">Me connecter et envoyer mon diplôme</NuxtLink>
    </div>
    <p><NuxtLink to="/confidentialite">Ce que devient la photo de votre diplôme</NuxtLink></p>
  </section>
</template>

<style scoped>
.accroche { font-size: 1.15rem; }
.boutons { margin-bottom: 14px; }
</style>
