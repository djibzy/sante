<script setup lang="ts">
const route = useRoute()
useSeoMeta({ title: 'Se connecter', robots: 'noindex' })
const { connexion } = useSession()
const telephone = ref('')
const motDePasse = ref('')
const erreur = ref('')
const envoi = ref(false)
// Le compte demande un second code (application d'authentification) : le champ paraît alors.
const secondFacteur = ref('')
const codeDemande = ref(false)
// Arrivée ici après la fermeture pour inactivité (voir plugins/inactivite.client.ts).
const inactivite = computed(() => route.query.motif === 'inactivite')

async function valider() {
  erreur.value = ''
  envoi.value = true
  try {
    await connexion(telephone.value, motDePasse.value, codeDemande.value ? secondFacteur.value : undefined)
    await navigateTo(cheminDeRetour(route.query.retour))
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
  <section class="conteneur formulaire">
    <div class="carte">
      <ImageScene scene="ensemble" class="image" />
      <h1>Se connecter</h1>
      <p class="aide">Le même compte que sur Bibou.</p>
      <p v-if="inactivite" class="alerte alerte-info" role="status">
        Session fermée après 15 minutes sans activité. Reconnectez-vous pour reprendre.
      </p>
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
      <p class="bas">Pas encore de compte ? <NuxtLink :to="{ path: '/inscription', query: route.query }">Créer un compte</NuxtLink></p>
    </div>
  </section>
</template>

<style scoped>
.formulaire { max-width: 460px; padding-top: 16px; }
.formulaire .carte { padding: 24px; }
.formulaire .image { width: calc(100% + 48px); height: 130px; aspect-ratio: auto; margin: -24px -24px 18px; border-radius: calc(var(--rayon) - 1px) calc(var(--rayon) - 1px) 0 0; }
.bas { margin: 0; font-size: 0.86rem; text-align: center; white-space: nowrap; }
.bas a { display: inline-flex; align-items: center; min-height: 40px; }
.bas:first-of-type { margin-top: 10px; }
.formulaire h1 { font-size: 1.3rem; }
</style>
