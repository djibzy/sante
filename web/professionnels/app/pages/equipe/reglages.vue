<script setup lang="ts">
import type { Reglages } from '~/types/professionnels'

useSeoMeta({ title: 'Réglages', robots: 'noindex' })
const { appeler } = useApiProfessionnels()
const { estGestionnaire } = useEquipe()
const reglages = reactive<Reglages>({ depots_ouverts: false, lien_telegram: '', responsable: '', contact: '', employeurs_ouverts: false, regle_verification: '' })
const etaitOuvert = reactive({ depots: false, employeurs: false })
const enRegle = ref(false)
const emploiPermis = ref(false)
// Un point de départ, à adapter avec les modérateurs ; rien n'est enregistré sans la gestion.
const MODELE = `1. Le nom sur le diplôme est celui du compte. Sinon, refuser et expliquer.
2. Le tampon, la signature, la date et le numéro du diplôme se lisent. Sinon, demander une autre photo.
3. Le métier choisi est celui du diplôme.
4. En cas de doute, appeler l'école ou l'Ordre avant de décider. Chercher leur numéro soi-même, ne pas prendre celui écrit sur la photo.
5. Diplôme étranger : demander l'équivalence à la personne, ou l'avis d'un second modérateur.
6. Ne jamais copier, photographier ni envoyer un diplôme à quelqu'un.
7. Ne pas décider pour un parent ou un proche : laisser l'autre modérateur le faire.`
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  Object.assign(reglages, await appeler<Reglages>('/api/v1/equipe/reglages'))
  Object.assign(etaitOuvert, { depots: reglages.depots_ouverts, employeurs: reglages.employeurs_ouverts })
})
const enregistrer = () => agir(async () => {
  await appeler('/api/v1/equipe/reglages', { method: 'PUT', body: { ...reglages } })
  enRegle.value = emploiPermis.value = false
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
        <label v-if="reglages.depots_ouverts && !etaitOuvert.depots" class="case">
          <input v-model="enRegle" type="checkbox" required>
          <span>La déclaration à l'APDP est faite et un juriste a confirmé que nous pouvons recevoir des diplômes.</span>
        </label>
        <h2>Offres des employeurs</h2>
        <label class="case"><input v-model="reglages.employeurs_ouverts" type="checkbox"> <span>Laisser un employeur déposer son offre, sans diplôme<br><span class="aide">Vous relisez chaque offre avant qu'elle paraisse.</span></span></label>
        <label v-if="reglages.employeurs_ouverts && !etaitOuvert.employeurs" class="case">
          <input v-model="emploiPermis" type="checkbox" required>
          <span>Un juriste a confirmé que nous pouvons relayer des offres d'emploi.</span>
        </label>
        <h2>Règle de vérification</h2>
        <div class="champ">
          <label for="regle">Ce que chaque modérateur doit suivre</label>
          <textarea id="regle" v-model="reglages.regle_verification" rows="8" maxlength="6000" />
          <span class="aide">Elle s'affiche à côté de chaque diplôme à vérifier.</span>
        </div>
        <p v-if="!reglages.regle_verification"><button type="button" class="bouton bouton-secondaire" @click="reglages.regle_verification = MODELE">Partir du modèle proposé</button></p>
        <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
      </form>
    </AccesCompte>
  </section>
</template>
