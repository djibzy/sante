<script setup lang="ts">
// « Ce numéro est-il valable ? », sans compte. Le code d'une carte professionnelle remplit la page :
// le numéro et le nom sont après le « # » de l'adresse, que le navigateur n'envoie à aucun serveur.
useSeoMeta({
  title: 'Vérifier un identifiant professionnel',
  description: 'Un candidat vous donne un identifiant Yasal Santé Pro ? Vérifiez en un instant que son diplôme a été contrôlé.',
})
const { appeler } = useApiProfessionnels()
const numero = ref('')
const nom = ref('')
const resultat = ref<{ valable: boolean, metier: string } | null>(null)
const erreur = ref('')
const envoi = ref(false)

async function verifier() {
  erreur.value = ''
  resultat.value = null
  envoi.value = true
  try {
    resultat.value = await appeler('/api/v1/verification', { method: 'POST', body: { numero: numero.value, nom: nom.value } })
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
onMounted(() => {
  const lu = new URLSearchParams(location.hash.slice(1))
  numero.value = lu.get('numero') ?? ''
  nom.value = lu.get('nom') ?? ''
  if (numero.value && nom.value) void verifier()
})
watch([numero, nom], () => { resultat.value = null })
</script>

<template>
  <section class="conteneur etroit">
    <h1>Ce numéro est-il valable ?</h1>
    <p>Chaque professionnel vérifié reçoit un identifiant. Écrivez-le avec le nom que la personne vous a donné.</p>
    <form class="carte bloc" @submit.prevent="verifier">
      <div class="grille-champs">
        <div class="champ"><label for="numero">Identifiant</label><input id="numero" v-model="numero" required maxlength="30" placeholder="YP-26-0001" autocomplete="off" autocapitalize="characters"></div>
        <div class="champ"><label for="nom">Prénom et nom</label><input id="nom" v-model="nom" required maxlength="120" autocomplete="off"></div>
      </div>
      <button type="submit" class="bouton" :disabled="envoi">Vérifier</button>
    </form>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="resultat" role="status" class="carte bloc" :class="resultat.valable ? 'oui' : 'non'">
      <template v-if="resultat.valable">
        <h2>Oui, il est valable</h2>
        <p><strong>{{ nom }}</strong>, {{ nomMetier(resultat.metier) }}. Un modérateur de Yasal Santé a vu son diplôme.</p>
        <p class="aide">Comparez avec sa pièce d'identité : l'identifiant ne prouve pas que la personne devant vous est bien celle-là.</p>
      </template>
      <template v-else>
        <h2>Nous ne pouvons pas le confirmer</h2>
        <p>Le numéro et le nom ne vont pas ensemble, ou l'identifiant n'est plus valable. Vérifiez l'orthographe, puis demandez à la personne sa carte professionnelle à jour.</p>
      </template>
    </div>
  </section>
</template>

<style scoped>
.oui { border-left: 6px solid var(--primaire); }
.non { border-left: 6px solid var(--or-du-mali); }
</style>
