<script setup lang="ts">
// Mot de passe oublié : un code par SMS, puis le nouveau mot de passe (connexion d'office).
// Sans SMS, l'équipe peut donner un code de secours : la personne passe alors droit à la saisie.
const route = useRoute()
useSeoMeta({ title: 'Mot de passe oublié', robots: 'noindex' })
const { demanderCode, reinitialiser } = useSession()
const etape = ref<'numero' | 'code'>('numero')
const telephone = ref('')
const code = ref('')
const motDePasse = ref('')
const confirmation = ref('')
const message = ref('')
const erreur = ref('')
const envoi = ref(false)
const { initData } = useMiniApp()
const suite = () => navigateTo(cheminDeRetour(route.query.retour))
// Compte protégé par un second code : il est demandé ici aussi, en plus du code reçu par SMS.
const secondFacteur = ref('')
const codeDemande = ref(false)

async function envoyerCode() {
  erreur.value = ''
  envoi.value = true
  try {
    message.value = await demanderCode(telephone.value)
    etape.value = 'code'
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}

/** Un code déjà en main (donné par l'équipe) : pas de SMS, qui annulerait ce code. */
function dejaUnCode() {
  erreur.value = ''
  if (!telephone.value.trim()) {
    erreur.value = 'Saisissez d\'abord le numéro de votre compte.'
    return
  }
  message.value = 'Saisissez le code que l\'équipe vous a donné, puis choisissez votre nouveau mot de passe.'
  etape.value = 'code'
}

async function valider() {
  erreur.value = ''
  if (motDePasse.value !== confirmation.value) {
    erreur.value = 'Les deux mots de passe ne sont pas identiques.'
    return
  }
  envoi.value = true
  try {
    await reinitialiser(telephone.value, code.value.trim(), motDePasse.value, codeDemande.value ? secondFacteur.value : undefined)
    await suite()
  } catch (e) {
    const attendu = secondFacteurAttendu(e)
    if (attendu) {
      codeDemande.value = true
      secondFacteur.value = ''
      await nextTick()
      document.getElementById('second-facteur')?.focus()
    }
    // Le code SMS reste valable : il suffit d'ajouter le code de l'application.
    if (attendu !== 'requis') erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="conteneur formulaire">
    <div class="carte">
      <h1>Mot de passe oublié</h1>
      <CharteAccesTelegram oublie :init-data="initData" espace="boutique" @pret="suite">
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <form v-if="etape === 'numero'" @submit.prevent="envoyerCode">
          <p class="aide">
            Vous recevez un code dans Telegram si votre compte y est relié, sinon par SMS quand ce service est en place.
            Sans code reçu, demandez-en un à l'équipe, puis choisissez «&nbsp;J'ai déjà un code&nbsp;».
          </p>
          <div class="champ">
            <label for="telephone">Numéro de téléphone</label>
            <input id="telephone" v-model="telephone" type="tel" inputmode="tel" autocomplete="tel" placeholder="76 12 34 56" required>
          </div>
          <button type="submit" class="bouton bouton-large" :disabled="envoi">Recevoir un code</button>
          <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="dejaUnCode">J'ai déjà un code</button>
        </form>
        <form v-else @submit.prevent="valider">
          <p class="alerte alerte-info" role="status">{{ message }}</p>
          <div class="champ">
            <label for="code">Code reçu</label>
            <input
              id="code" v-model="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}"
              maxlength="6" placeholder="6 chiffres" required
            >
          </div>
          <div class="champ">
            <label for="nouveau">Nouveau mot de passe</label>
            <input id="nouveau" v-model="motDePasse" type="password" autocomplete="new-password" minlength="8" maxlength="128" required>
            <span class="aide">8 caractères au moins (12 pour un compte de l'équipe).</span>
          </div>
          <div class="champ">
            <label for="confirmation">Confirmer le mot de passe</label>
            <input id="confirmation" v-model="confirmation" type="password" autocomplete="new-password" minlength="8" maxlength="128" required>
          </div>
          <CharteChampSecondFacteur
            v-if="codeDemande" v-model="secondFacteur"
            aide="Votre compte est protégé par un second code : il est demandé en plus du code reçu."
          />
          <button type="submit" class="bouton bouton-large" :disabled="envoi">Changer mon mot de passe</button>
          <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="envoyerCode">Recevoir un nouveau code</button>
        </form>
      </CharteAccesTelegram>
      <p class="bas"><NuxtLink :to="{ path: '/connexion', query: route.query }">Retour à la connexion</NuxtLink></p>
    </div>
  </section>
</template>

<style scoped>
.formulaire { max-width: 460px; padding-top: 32px; }
.formulaire .carte { padding: 24px; }
form { display: grid; gap: 4px; }
form .bouton-discret { justify-self: center; margin-top: 8px; }
.bas { margin: 16px 0 0; text-align: center; }
</style>
