<script setup lang="ts">
// La porte de « Voir comme », pour les gestionnaires (VoirComme.vue).
useSeoMeta({ title: 'Voir comme, Yasal Santé', robots: 'noindex' })
const { utilisateur, prete, attendre, connexion } = useSession()
const acces = reactive({ telephone: '', motDePasse: '', code: '', codeDemande: false })
const erreur = ref('')
const attente = ref(false)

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
onMounted(attendre)
</script>

<template>
  <div class="page">
    <CharteBandeauEssai />
    <EnTete />
    <main class="conteneur ecran">
      <p v-if="!prete" role="status">Chargement…</p>
      <VoirComme v-else-if="utilisateur" />
      <section v-else class="carte bloc">
        <h1>Voir comme un autre utilisateur</h1>
        <form @submit.prevent="seConnecter">
          <p>Réservé aux gestionnaires. Connectez-vous pour continuer.</p>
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
.ecran { max-width: 1000px; padding-block: 28px 64px; }
h1 { font-size: 1.9rem; }
.bloc { max-width: 620px; padding: 20px; background: #fff; }
form { display: grid; gap: 14px; margin-top: 12px; }
.champ { margin: 0; }
.bouton { justify-self: start; }
</style>
