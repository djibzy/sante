<script setup lang="ts">
import type { Reglages } from '~/types/professionnels'

useSeoMeta({ title: 'Réglages', robots: 'noindex' })
const { appeler } = useApiProfessionnels()
const { estGestionnaire } = useEquipe()
const reglages = reactive<Reglages>({ depots_ouverts: false, lien_telegram: '', responsable: '', contact: '' })
const etaitOuvert = ref(false)
const enRegle = ref(false)
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  Object.assign(reglages, await appeler<Reglages>('/api/v1/equipe/reglages'))
  etaitOuvert.value = reglages.depots_ouverts
})
const enregistrer = () => agir(async () => {
  await appeler('/api/v1/equipe/reglages', { method: 'PUT', body: { ...reglages } })
  enRegle.value = false
  return 'Réglages enregistrés.'
})
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte equipe @pret="estGestionnaire && ouvrir()">
      <OngletsEquipe />
      <h1>Réglages</h1>
      <p v-if="!estGestionnaire">Cet écran est réservé à la gestion.</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <form v-if="charge" class="carte bloc" @submit.prevent="enregistrer">
        <h2>Notice sur les données</h2>
        <div class="champ"><label for="responsable">Responsable des données</label><input id="responsable" v-model="reglages.responsable" maxlength="160" placeholder="La personne ou la société qui en répond"></div>
        <div class="champ"><label for="contact">Son contact</label><input id="contact" v-model="reglages.contact" maxlength="160" placeholder="Téléphone ou adresse électronique"></div>
        <h2>Groupe Telegram privé</h2>
        <div class="champ">
          <label for="lien">Lien d'invitation</label>
          <input id="lien" v-model="reglages.lien_telegram" type="url" placeholder="https://t.me/+…">
          <span class="aide">Seuls les professionnels vérifiés le voient. Dans Telegram, créez ce lien avec « Demander l'approbation d'un administrateur » : un lien recopié ailleurs ne suffira pas pour entrer.</span>
        </div>
        <h2>Demandes de vérification</h2>
        <label class="case"><input v-model="reglages.depots_ouverts" type="checkbox"> <span>Recevoir des diplômes</span></label>
        <label v-if="reglages.depots_ouverts && !etaitOuvert" class="case">
          <input v-model="enRegle" type="checkbox" required>
          <span>La déclaration à l'APDP est faite et un juriste a confirmé que nous pouvons recevoir des diplômes.</span>
        </label>
        <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
      </form>
    </AccesCompte>
  </section>
</template>
