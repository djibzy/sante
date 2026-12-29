<script setup lang="ts">
// Le compte est commun à tous les produits Yasal. Il n'ouvre aucune promotion à lui seul : la
// personne donne ensuite le code de sa promotion, puis l'équipe l'accepte.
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
const initData = useInitData()
const suite = () => navigateTo(route.query.retour ? cheminDeRetour(route.query.retour) : '/rejoindre')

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
  <section class="conteneur page-compte">
    <div class="carte">
      <h1>Créer un compte</h1>
      <p class="aide">Un seul compte Yasal pour tous nos services. Vous donnerez ensuite le code de votre promotion.</p>
      <CharteAccesTelegram :init-data="initData" espace="formation" @pret="suite">
        <template #aide-nom>
          <span class="aide">Votre vrai nom, comme à l'école. L'équipe seule le voit, sauf si vous présentez un staff.</span>
        </template>
        <template #conditions>
          J'accepte les <a :href="`${config.public.siteBoutique}/conditions`" target="_blank" rel="noopener">conditions d'utilisation</a>
          du compte Yasal et la façon dont mes données sont traitées
          (<NuxtLink to="/confidentialite" target="_blank">confidentialité</NuxtLink>).
        </template>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <form @submit.prevent="valider">
          <div class="champ">
            <label for="nom">Prénom et nom</label>
            <input id="nom" v-model="formulaire.nom" autocomplete="name" required minlength="2">
            <span class="aide">Votre vrai nom, comme à l'école. L'équipe seule le voit, sauf si vous présentez un staff.</span>
          </div>
          <div class="champ">
            <label for="telephone">Numéro de téléphone</label>
            <input id="telephone" v-model="formulaire.telephone" type="tel" inputmode="tel" autocomplete="tel" placeholder="76 12 34 56" required>
            <span class="aide">Il sert à vous connecter. Pour un numéro hors du Mali, ajoutez l'indicatif (+226…).</span>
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
