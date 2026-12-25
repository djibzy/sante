<script setup lang="ts">
// Demander sa place à une formation, sans compte. L'organisateur rappelle.
const props = defineProps<{ formation: string }>()
const { appeler } = useApiProfessionnels()
const saisie = reactive({ nom: '', telephone: '', precision: '', accepte: false })
const erreur = ref('')
const envoi = ref(false)
const envoyee = ref(false)
async function envoyer() {
  erreur.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/formations/${props.formation}/inscription`, { method: 'POST', body: { ...saisie } })
    envoyee.value = true
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <p v-if="envoyee" class="alerte alerte-succes" role="status">C'est envoyé. L'organisateur vous rappelle pour confirmer votre place.</p>
  <form v-else @submit.prevent="envoyer">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div class="grille-champs">
      <div class="champ"><label for="nom">Prénom et nom</label><input id="nom" v-model="saisie.nom" autocomplete="name" required minlength="2" maxlength="120"></div>
      <div class="champ"><label for="telephone">Numéro de téléphone</label><input id="telephone" v-model="saisie.telephone" type="tel" inputmode="tel" autocomplete="tel" required maxlength="30" placeholder="76 12 34 56"></div>
    </div>
    <div class="champ"><label for="precision">Un mot pour l'organisateur (facultatif)</label><input id="precision" v-model="saisie.precision" maxlength="300" placeholder="Votre métier, votre structure"></div>
    <label class="case"><input v-model="saisie.accepte" type="checkbox" required> <span>J'accepte que mon nom et mon numéro soient donnés à l'organisateur. <NuxtLink to="/confidentialite" target="_blank">Vos données</NuxtLink></span></label>
    <button type="submit" class="bouton" :disabled="envoi">Demander ma place</button>
  </form>
</template>

<style scoped>
.bouton { margin-bottom: 14px; }
</style>
