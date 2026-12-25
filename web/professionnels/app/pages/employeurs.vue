<script setup lang="ts">
import type { Notice } from '~/types/professionnels'

// Une clinique, un CSCom ou une pharmacie dépose son offre : un compte Yasal suffit.
useSeoMeta({
  title: 'Déposer une offre d\'emploi',
  description: 'Cliniques, CSCom, pharmacies : déposez votre offre d\'emploi. Elle est relue, puis montrée aux professionnels de santé dont le diplôme est vérifié.',
})
const { data: notice } = await useCatalogueFetch<Notice>('/api/v1/notice')
const { utilisateur, attendre } = useSession()
// Page publique : rien d'autre ne retrouve la session d'une personne déjà connectée.
const verifie = ref(false)
onMounted(async () => {
  await attendre()
  verifie.value = true
})
const compte = (chemin: string) => ({ path: chemin, query: { retour: '/employeurs' } })
</script>

<template>
  <section class="conteneur etroit">
    <h1>Recruter un professionnel de santé</h1>
    <p>Déposez votre offre d'emploi. L'équipe la relit, puis elle paraît chez les professionnels dont le diplôme est vérifié. C'est gratuit, pour vous comme pour eux.</p>
    <p v-if="!notice?.employeurs_ouverts" class="alerte alerte-info" role="status">
      Le dépôt des offres n'est pas encore ouvert.<template v-if="notice?.contact"> D'ici là, écrivez-nous : {{ notice.contact }}.</template>
    </p>
    <template v-else>
      <p v-if="!verifie" class="aide" role="status">Chargement…</p>
      <MesAnnonces v-else-if="utilisateur" employeur />
      <div v-else class="carte bloc">
        <h2>Un compte suffit, sans diplôme</h2>
        <p>Il sert à suivre votre offre, à la corriger et à la fermer quand le poste est pourvu.</p>
        <div class="boutons">
          <NuxtLink :to="compte('/inscription')" class="bouton">Créer mon compte</NuxtLink>
          <NuxtLink :to="compte('/connexion')" class="bouton bouton-secondaire">J'ai déjà un compte</NuxtLink>
        </div>
      </div>
    </template>
    <p>Un candidat vous donne son identifiant professionnel ? <NuxtLink to="/verifier">Vérifiez-le ici</NuxtLink>.</p>
  </section>
</template>
