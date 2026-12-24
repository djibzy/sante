<script setup lang="ts">
// « Mon compte » : corriger son nom.
const { utilisateur, corrigerNom } = useSession()
const ouvert = ref(false)
const nom = ref('')
const erreur = ref('')
const attente = ref(false)

function ouvrir() {
  nom.value = utilisateur.value?.nom ?? ''
  erreur.value = ''
  ouvert.value = true
}
async function valider() {
  erreur.value = ''
  attente.value = true
  try {
    await corrigerNom(nom.value)
    ouvert.value = false
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    attente.value = false
  }
}
</script>

<template>
  <form v-if="ouvert" class="nom" @submit.prevent="valider">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div class="champ"><label for="nom-compte">Votre nom</label><input id="nom-compte" v-model="nom" autocomplete="name" minlength="2" maxlength="120" required></div>
    <button type="submit" class="bouton" :disabled="attente">Enregistrer</button>
    <button type="button" class="bouton bouton-discret" @click="ouvert = false">Annuler</button>
  </form>
  <p v-else class="nom"><strong>{{ utilisateur?.nom }}</strong> <button type="button" class="bouton bouton-discret" @click="ouvrir">Corriger mon nom</button></p>
</template>

<style scoped>
.nom { width: 100%; margin: 0; }
</style>
