<script setup lang="ts">
// Réservé à l'équipe : chercher un centre ne demande aucun compte.
const route = useRoute()
const config = useRuntimeConfig()
useSeoMeta({ title: 'Se connecter', robots: 'noindex' })
const { connexion } = useSession()
const telephone = ref('')
const motDePasse = ref('')
const erreur = ref('')
const envoi = ref(false)
// Le compte demande un second code (application d'authentification) : le champ paraît alors.
const secondFacteur = ref('')
const codeDemande = ref(false)

async function valider() {
  erreur.value = ''
  envoi.value = true
  try {
    await connexion(telephone.value, motDePasse.value, codeDemande.value ? secondFacteur.value : undefined)
    await navigateTo(route.query.retour ? cheminDeRetour(route.query.retour) : '/equipe')
  } catch (e) {
    const attendu = secondFacteurAttendu(e)
    if (attendu) {
      codeDemande.value = true
      secondFacteur.value = ''
      await nextTick()
      document.getElementById('second-facteur')?.focus()
    }
    // Le code manque : ce n'est pas une erreur, le champ vient de paraître avec sa consigne.
    if (attendu !== 'requis') erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="conteneur page-compte">
    <div class="carte">
      <h1>Se connecter</h1>
      <p class="aide">Votre compte Yasal : le même numéro et le même mot de passe que sur les autres sites de Yasal Santé.</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <form @submit.prevent="valider">
        <div class="champ">
          <label for="telephone">Numéro de téléphone</label>
          <input id="telephone" v-model="telephone" type="tel" inputmode="tel" autocomplete="tel" placeholder="76 12 34 56" required>
          <span class="aide">Celui de votre compte, ou celui du Telegram que vous y avez relié.</span>
        </div>
        <div class="champ">
          <label for="mot-de-passe">Mot de passe</label>
          <input id="mot-de-passe" v-model="motDePasse" type="password" autocomplete="current-password" required>
        </div>
        <CharteChampSecondFacteur v-if="codeDemande" v-model="secondFacteur" />
        <button type="submit" class="bouton bouton-large" :disabled="envoi">Se connecter</button>
      </form>
      <p class="bas">
        <NuxtLink :to="{ path: '/mot-de-passe-oublie', query: route.query }">Mot de passe oublié ?</NuxtLink>
      </p>
      <p class="bas">Pas encore de compte ? <a :href="`${config.public.siteBoutique}/inscription`">Créer un compte</a></p>
    </div>
  </section>
</template>
