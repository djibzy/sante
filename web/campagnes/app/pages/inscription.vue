<script setup lang="ts">
// Le compte est commun à tous les produits Yasal. Il ne donne aucun accès à Campagnes à lui
// seul : après l'inscription, la personne demande son espace (notice, accord, décision).
const route = useRoute()
const config = useRuntimeConfig()
useSeoMeta({ title: 'Créer un compte', robots: 'noindex' })
const { inscription } = useSession()
const formulaire = reactive({
  nom: '',
  telephone: '',
  mot_de_passe: '',
  langue: 'fr',
  accepte_conditions: false,
})
const erreur = ref('')
const envoi = ref(false)
const suite = () => navigateTo(route.query.retour ? cheminDeRetour(route.query.retour) : '/demande')

async function valider() {
  erreur.value = ''
  envoi.value = true
  try {
    await inscription({ ...formulaire })
    await suite()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section class="conteneur formulaire">
    <div class="carte">
      <ImageScene scene="ensemble" class="image" />
      <h1>Créer un compte</h1>
      <p class="aide">Un seul compte pour tous les services Yasal.</p>
      <CharteAccesTelegram @pret="suite">
        <template #conditions>
          J'accepte les <a :href="`${config.public.siteBoutique}/conditions`" target="_blank" rel="noopener">conditions d'utilisation</a>
          du compte Yasal et la façon dont mes données sont traitées
          (<NuxtLink to="/confidentialite" target="_blank">confidentialité</NuxtLink>).
        </template>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <form @submit.prevent="valider">
          <div class="champ">
            <label for="nom">Prénom et nom</label>
            <input id="nom" v-model="formulaire.nom" autocomplete="name" placeholder="Awa Traoré" required minlength="2">
          </div>
          <div class="champ">
            <label for="telephone">Numéro de téléphone</label>
            <input id="telephone" v-model="formulaire.telephone" type="tel" inputmode="tel" autocomplete="tel" placeholder="76 12 34 56" required>
            <span class="aide">Hors du Mali, ajoutez l'indicatif (+226…).</span>
          </div>
          <div class="champ">
            <label for="mot-de-passe">Mot de passe</label>
            <input id="mot-de-passe" v-model="formulaire.mot_de_passe" type="password" autocomplete="new-password" required minlength="8">
            <span class="aide">8 caractères au moins.</span>
          </div>
          <label class="case">
            <input v-model="formulaire.accepte_conditions" type="checkbox" required>
            <span>
              J'accepte les <a :href="`${config.public.siteBoutique}/conditions`" target="_blank" rel="noopener">conditions d'utilisation</a>
              du compte Yasal et la façon dont mes données sont traitées
              (<NuxtLink to="/confidentialite" target="_blank">confidentialité</NuxtLink>).
            </span>
          </label>
          <button type="submit" class="bouton bouton-large" :disabled="envoi">Créer mon compte</button>
        </form>
      </CharteAccesTelegram>
      <p class="bas">Déjà un compte ? <NuxtLink :to="{ path: '/connexion', query: route.query }">Se connecter</NuxtLink></p>
    </div>
  </section>
</template>

<style scoped>
.formulaire { max-width: 460px; padding-top: 16px; }
.formulaire .carte { padding: 24px; }
.formulaire .image { width: calc(100% + 48px); height: 130px; aspect-ratio: auto; margin: -24px -24px 18px; border-radius: calc(var(--rayon) - 1px) calc(var(--rayon) - 1px) 0 0; }
.bas { margin: 10px 0 0; font-size: 0.86rem; text-align: center; white-space: nowrap; }
.bas a { display: inline-flex; align-items: center; min-height: 40px; }
</style>
