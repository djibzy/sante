<script setup lang="ts">
import type { ReglagesBoutique } from '~/composables/useWhatsapp'

// Réglage du propriétaire : l'adresse et les horaires montrés en bas de page et sur la page
// « Nous contacter », et le lien d'itinéraire (Google Maps ou OpenStreetMap). Vide : l'adresse
// et les horaires de la configuration du serveur restent montrés, sans bouton d'itinéraire.
const { appeler } = useApiBoutique()
const { reglages } = await useReglagesBoutique()
const saisie = reactive({
  adresse: reglages.value?.coordonnees?.adresse ?? '',
  horaires: reglages.value?.coordonnees?.horaires ?? '',
  itineraire: reglages.value?.coordonnees?.itineraire ?? '',
})
const erreur = ref('')
const enregistre = ref(false)
const envoi = ref(false)

async function enregistrer() {
  erreur.value = ''
  enregistre.value = false
  envoi.value = true
  try {
    const nouveaux = await appeler<ReglagesBoutique>('/api/v1/admin/reglages/coordonnees', {
      method: 'PUT',
      body: {
        adresse: saisie.adresse.trim() || null,
        horaires: saisie.horaires.trim() || null,
        itineraire: saisie.itineraire.trim() || null,
      },
    })
    saisie.itineraire = nouveaux.coordonnees?.itineraire ?? ''
    await refreshNuxtData(CLE_REGLAGES)
    enregistre.value = true
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <form class="carte bloc adresse-boutique" @submit.prevent="enregistrer">
    <h2>Venir à la boutique</h2>
    <p class="aide">
      Montré en bas de chaque page et sur la page « Nous contacter ». Pour l'itinéraire : dans
      Google Maps, cherchez la boutique, touchez « Partager », puis copiez le lien ici.
    </p>
    <div class="champ">
      <label for="boutique-adresse">Adresse</label>
      <input id="boutique-adresse" v-model="saisie.adresse" maxlength="200" autocomplete="off" placeholder="Hamdallaye ACI 2000, rue 440, porte 12, Bamako">
    </div>
    <div class="champ">
      <label for="boutique-horaires">Horaires</label>
      <input id="boutique-horaires" v-model="saisie.horaires" maxlength="200" autocomplete="off" placeholder="Du lundi au samedi, de 9 h à 18 h">
    </div>
    <div class="champ">
      <label for="boutique-itineraire">Lien d'itinéraire (Google Maps)</label>
      <input id="boutique-itineraire" v-model="saisie.itineraire" type="text" inputmode="url" maxlength="200" autocomplete="off" placeholder="https://maps.app.goo.gl/…">
    </div>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <p v-if="enregistre" class="alerte alerte-succes" role="status">Adresse enregistrée : elle est sur le site.</p>
    <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Enregistrer l'adresse</button>
  </form>
</template>
