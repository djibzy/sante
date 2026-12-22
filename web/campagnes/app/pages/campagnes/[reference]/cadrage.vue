<script setup lang="ts">
import type { Campagne, Structure } from '~/types/campagnes'
import type { Cadrage } from '~/utils/cadrage'

// Corriger le cadrage. Sur une campagne lancée, une correction ne peut pas retirer un prérequis.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Cadrage', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const structures = ref<Structure[]>([])
const initial = ref<Cadrage | null>(null)
const erreur = ref('')
const envoi = ref(false)
const { oublier } = useBrouillons()
const reprise = computed(() => `cadrage-${reference.value.toUpperCase()}`)

quandPret(async () => {
  await chargerCampagne()
  if (campagne.value) initial.value = cadrageDe(campagne.value)
  try {
    structures.value = await appeler<Structure[]>('/api/v1/structures')
  } catch (e) {
    erreur.value = messageApi(e)
  }
}, PILOTAGE)

async function enregistrer(cadrage: Cadrage) {
  if (!campagne.value) return
  erreur.value = ''
  envoi.value = true
  try {
    campagne.value = await appeler<Campagne>(`/api/v1/campagnes/${reference.value}`, {
      method: 'PATCH', body: corpsCadrage(cadrage, campagne.value.revision),
    })
    oublier(reprise.value)
    await navigateTo(`/campagnes/${reference.value}`)
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) {
      // Quelqu'un a modifié la campagne entre-temps : le formulaire repart de sa version.
      await chargerCampagne()
      initial.value = campagne.value ? cadrageDe(campagne.value) : cadrage
    } else {
      initial.value = cadrage
    }
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesRole :roles="PILOTAGE">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <h2>Modifier le cadrage</h2>
      <p v-if="$route.query.copie" class="alerte alerte-succes" role="status">Copie de {{ $route.query.copie }} créée, en brouillon. Donnez-lui son nom et ses dates ; ses activités et ses textes sont à dater et à valider de nouveau.</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="campagne && !campagne.ouverte" class="alerte alerte-info" role="note">Cette campagne est clôturée : son cadrage ne se modifie plus.</p>
      <FormulaireCadrage v-else-if="initial" :initial="initial" :structures="structures" libelle="Enregistrer le cadrage" :envoi="envoi" :reprise="reprise" @enregistrer="enregistrer">
        <NuxtLink :to="`/campagnes/${reference}`" class="bouton bouton-discret">Annuler</NuxtLink>
      </FormulaireCadrage>
      <!-- L'identité se règle aussi une fois la campagne clôturée : les attestations se remettent après. -->
      <FormulaireIdentite v-if="campagne && campagne.cycle !== 'archivee'" id="identite" :campagne="campagne" @enregistree="c => campagne = c" />
      <FormulaireAttestation v-if="campagne && campagne.cycle !== 'archivee'" id="attestation" :key="campagne.revision" :campagne="campagne" @enregistree="c => campagne = c" />
      <FormulaireLogos v-if="campagne && campagne.cycle !== 'archivee'" id="logos" :reference="campagne.reference" :revision="campagne.revision" @revision="r => { if (campagne) campagne.revision = r }" />
      <p v-if="campagne" class="kit-lien"><NuxtLink :to="`/kit/${campagne.reference}`">Voir le kit de la campagne (cadres et bandeaux pour les photos et les vidéos)</NuxtLink></p>
    </AccesRole>
  </section>
</template>

<style scoped>
.etroit { max-width: 820px; }
h2 { margin-top: 0; }
.kit-lien { margin-top: 16px; font-weight: 600; }
</style>
