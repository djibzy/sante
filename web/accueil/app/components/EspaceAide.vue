<script setup lang="ts">
// Enveloppe des écrans de l'équipe d'aide (« Aider une personne », « Messages des visiteurs ») :
// réservés au rôle « comptes:aide » avec le second code. Le serveur vérifie aussi, à chaque appel.
defineProps<{ titre: string }>()
const emit = defineEmits<{ pret: [] }>()
const { utilisateur, attendre, connexion, aLeRole } = useSession()
const secondCodeExige = useSecondCodeExige()
const pret = ref(false)
const permis = computed(() => aLeRole('comptes:aide'))
const ouvert = computed(() => pret.value && permis.value && !secondCodeExige.value && !!utilisateur.value?.second_facteur_actif)
watch(ouvert, oui => oui && emit('pret'))

const erreur = ref('')
const attente = ref(false)
const acces = reactive({ telephone: '', motDePasse: '', code: '', codeDemande: false })
async function seConnecter() {
  erreur.value = ''
  attente.value = true
  try {
    await connexion(acces.telephone, acces.motDePasse, acces.codeDemande ? acces.code : undefined)
    acces.motDePasse = acces.code = ''
  } catch (e) {
    if (secondFacteurAttendu(e)) acces.codeDemande = true
    if (secondFacteurAttendu(e) !== 'requis') erreur.value = messageErreur(e)
  } finally {
    attente.value = false
  }
}
onMounted(async () => {
  await attendre()
  pret.value = true
})
</script>

<template>
  <div class="page">
    <CharteBandeauEssai />
    <EnTete />
    <main class="conteneur ecran">
      <p v-if="!pret" role="status">Chargement…</p>
      <CharteSecondCodeExige v-else-if="permis && !ouvert" />
      <template v-else-if="permis">
        <nav class="ecrans" aria-label="Écrans de l'aide">
          <NuxtLink to="/messages-visiteurs">Messages des visiteurs</NuxtLink>
          <NuxtLink to="/aide-comptes">Aider une personne</NuxtLink>
        </nav>
        <slot />
      </template>
      <section v-else class="carte connexion">
        <h1>{{ titre }}</h1>
        <p v-if="utilisateur">Ce compte n'a pas accès à cet écran.</p>
        <form v-else @submit.prevent="seConnecter">
          <p>Réservé à l'équipe. Connectez-vous pour continuer.</p>
          <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
          <div class="champ"><label for="telephone">Votre numéro de téléphone</label><input id="telephone" v-model="acces.telephone" type="tel" inputmode="tel" autocomplete="tel" required></div>
          <div class="champ"><label for="mot-de-passe">Votre mot de passe</label><input id="mot-de-passe" v-model="acces.motDePasse" type="password" autocomplete="current-password" required></div>
          <CharteChampSecondFacteur v-if="acces.codeDemande" v-model="acces.code" />
          <button type="submit" class="bouton" :disabled="attente">Se connecter</button>
        </form>
      </section>
    </main>
    <PiedAccueil />
  </div>
</template>

<style scoped>
.page { min-height: 100vh; display: flex; flex-direction: column; }
main { flex: 1; }
.ecran { max-width: 720px; padding-block: 28px 64px; }
.ecrans { display: flex; flex-wrap: wrap; gap: 0 22px; margin-bottom: 14px; }
.ecrans a { display: inline-flex; align-items: center; min-height: 44px; }
.ecrans .router-link-exact-active { color: var(--texte); font-weight: 700; text-decoration: none; }
.connexion { display: grid; gap: 14px; padding: 20px; background: #fff; }
.connexion h1 { font-size: 1.9rem; }
.connexion form { display: grid; gap: 14px; }
.connexion .champ { margin: 0; }
.connexion .bouton { justify-self: start; }
</style>
