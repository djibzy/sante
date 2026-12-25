<script setup lang="ts">
// Envoyer aujourd'hui un texte déjà écrit, sur les réseaux habituels, sans refaire un kit.
const { reference, campagne, chargerCampagne } = useCampagne()
useSeoMeta({ title: 'Envoyer un texte déjà prêt' })
const { quandPret } = useMoi()
quandPret(chargerCampagne, PILOTAGE)
</script>

<template>
  <div class="rubrique">
    <AccesRole :roles="PILOTAGE">
      <LancerJournee v-if="campagne && campagne.mode !== 'physique'" :campagne="campagne" :reference="reference" />
      <p v-if="campagne && !campagne.ouverte" class="alerte alerte-info" role="note">Cette campagne est clôturée : plus de nouvelle mission.</p>
      <p v-if="!campagne" class="aide" role="status">Chargement…</p>
    </AccesRole>
  </div>
</template>
