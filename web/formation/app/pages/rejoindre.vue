<script setup lang="ts">
useSeoMeta({ title: 'Rejoindre ma promotion', robots: 'noindex' })
const route = useRoute()
const { appeler } = useApiFormation()
// Un lien « /rejoindre?code=… » partagé par l'école remplit le code.
const code = ref(typeof route.query.code === 'string' ? route.query.code : '')
const pseudonyme = ref('')
const accepte = ref(false)
const erreur = ref('')
const envoi = ref(false)

async function valider() {
  erreur.value = ''
  envoi.value = true
  try {
    await appeler('/api/v1/inscriptions', { method: 'POST', body: { code: code.value, pseudonyme: pseudonyme.value, accepte_notice: accepte.value } })
    await navigateTo('/espace')
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="conteneur page-compte">
    <AccesCompte>
      <div class="carte">
        <h1>Rejoindre ma promotion</h1>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <form @submit.prevent="valider">
          <div class="champ">
            <label for="code">Code de la promotion</label>
            <input id="code" v-model="code" class="code" autocomplete="off" autocapitalize="characters" required minlength="4" maxlength="20">
            <span class="aide">Il vous est donné par l'équipe ou par votre responsable de classe.</span>
          </div>
          <div class="champ">
            <label for="pseudonyme">Pseudonyme</label>
            <input id="pseudonyme" v-model="pseudonyme" autocomplete="nickname" required minlength="2" maxlength="40">
            <span class="aide">C'est le nom que votre promotion verra dans le classement.</span>
          </div>
          <label class="case">
            <input v-model="accepte" type="checkbox" required>
            <span>J'ai lu <NuxtLink to="/confidentialite" target="_blank">ce que Formation garde sur moi</NuxtLink> et je l'accepte.</span>
          </label>
          <button type="submit" class="bouton bouton-large" :disabled="envoi">Envoyer ma demande</button>
        </form>
        <p class="bas"><NuxtLink to="/ecole">Vous représentez une école abonnée ?</NuxtLink></p>
      </div>
    </AccesCompte>
  </section>
</template>

<style scoped>
.code { text-transform: uppercase; letter-spacing: 0.12em; font-weight: 650; }
</style>
