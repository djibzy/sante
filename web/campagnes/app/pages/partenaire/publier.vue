<script setup lang="ts">
import type { EspacePartenaire } from '~/types/campagnes'

// Un partenaire publie une mission sur sa chaîne, comme un vidéaste sur la sienne. Elle s'ouvre
// aux bénévoles après l'accord du propriétaire, qui veille à ce qu'un message de santé soit juste.
useSeoMeta({ title: 'Publier sur ma chaîne', robots: 'noindex' })
const route = useRoute()
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const espace = ref<EspacePartenaire | null>(null)
const erreur = ref('')
const reference = computed(() => String(route.query.campagne ?? ''))
const campagne = computed(() => espace.value?.campagnes.find(c => c.reference === reference.value) ?? null)

quandPret(async () => {
  try {
    espace.value = await appeler<EspacePartenaire>('/api/v1/espace-partenaire')
  } catch (e) {
    erreur.value = messageApi(e)
  }
}, ['partenaire'])
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="['partenaire']">
      <p class="sur-titre"><NuxtLink to="/partenaire">Espace partenaire</NuxtLink></p>
      <h1>Publier sur ma chaîne</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <template v-if="espace">
        <p v-if="!campagne" class="alerte alerte-info" role="note">Choisissez une campagne depuis votre espace.</p>
        <template v-else>
          <p class="rappel">{{ espace.structure }} · {{ campagne.nom }}</p>
          <p class="aide">Votre mission s'ouvrira aux bénévoles après l'accord de YASAL. Vous la retrouvez dans la Bibliothèque, marquée « en attente ».</p>
          <p v-if="!campagne.ouverte" class="alerte alerte-info" role="note">Cette campagne est clôturée : plus de nouvelle mission.</p>
          <FormulairePublication
            v-else :reference="campagne.reference" :debut="campagne.debut_le" :fin="campagne.fin_le"
            :relecture="campagne.relecture_clinique_requise" partenaire
          />
          <p><NuxtLink :to="`/bibliotheque?campagne=${campagne.reference}`">Voir la Bibliothèque de la campagne</NuxtLink></p>
        </template>
      </template>
    </AccesRole>
  </section>
</template>
