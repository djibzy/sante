<script setup lang="ts">
// Le compte vit dans le service Comptes, commun à tous les produits. Ici : relier Telegram, la
// sécurité, et les données gardées par le marché (les télécharger, les effacer).
useSeoMeta({ title: 'Mon compte', robots: 'noindex' })
const { utilisateur, deconnexion } = useSession()
const { autorise } = useEquipe()
const { telecharger, appeler } = useApiMarche()
const effacement = ref(false)
const empechement = ref('')
const { erreur, message, envoi, agir } = useActions(async () => {})

const recuperer = () => agir(() => telecharger('/api/v1/moi/donnees', 'mes-donnees-boutique.json'))
const demanderEffacement = () => agir(async () => {
  const etat = await appeler<{ possible: boolean, motif: string }>('/api/v1/moi/oubli')
  empechement.value = etat.motif
  effacement.value = etat.possible
})
const effacer = () => agir(async () => {
  await appeler('/api/v1/moi/oubli', { method: 'POST' })
  effacement.value = false
  return 'C\'est fait : vos données de la boutique sont effacées.'
})
async function sortir() {
  await deconnexion()
  await navigateTo('/')
}
</script>

<template>
  <div class="etroit">
    <AccesCompte titre="Mon compte" invitation="Un compte sert à vendre et à retrouver vos commandes partout. Pour acheter, il n'est pas obligatoire.">
      <h1>Mon compte</h1>
      <div class="pile">
        <div v-if="utilisateur" class="carte bloc">
          <p><strong>{{ utilisateur.nom }}</strong><br>{{ formaterTelephone(utilisateur.telephone) }}</p>
          <div class="boutons">
            <NuxtLink to="/commandes" class="bouton">Mes commandes</NuxtLink>
            <NuxtLink to="/vendeur" class="bouton bouton-secondaire">Espace vendeur</NuxtLink>
            <NuxtLink v-if="autorise" to="/equipe" class="bouton bouton-secondaire">Équipe</NuxtLink>
          </div>
          <CharteBoutonDeconnexion @confirmer="sortir" />
        </div>
        <section class="carte bloc" aria-labelledby="titre-telegram">
          <h2 id="titre-telegram">Telegram</h2>
          <p>Reliez votre compte pour être prévenu dans Telegram : votre commande est prête, ou un client commande chez vous.</p>
          <CharteTelegram />
        </section>
        <section v-if="autorise" class="carte bloc" aria-labelledby="titre-code">
          <h2 id="titre-code">Second code de connexion</h2>
          <CharteSecondFacteur />
        </section>
        <section class="carte bloc" aria-labelledby="titre-donnees">
          <h2 id="titre-donnees">Mes données dans la boutique</h2>
          <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
          <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
          <div v-if="empechement" class="alerte alerte-info" role="status">Effacement impossible pour le moment : {{ empechement }}</div>
          <p><NuxtLink to="/confidentialite">Ce que la boutique garde, et qui voit quoi</NuxtLink></p>
          <div v-if="!effacement" class="boutons">
            <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="recuperer">Télécharger mes données</button>
            <button type="button" class="bouton bouton-discret danger" :disabled="envoi" @click="demanderEffacement">Effacer mes données</button>
          </div>
          <div v-else role="alert">
            <p>Vos commandes perdent votre nom, votre numéro et votre adresse. Si vous vendez, votre boutique ferme pour toujours. Votre compte Yasal reste ouvert.</p>
            <div class="boutons">
              <button type="button" class="bouton effacer" :disabled="envoi" @click="effacer">Effacer définitivement</button>
              <button type="button" class="bouton bouton-discret" @click="effacement = false">Annuler</button>
            </div>
          </div>
        </section>
      </div>
    </AccesCompte>
  </div>
</template>

<style scoped>
h2 { font-size: 1.25rem; margin-bottom: 8px; }
.effacer, .effacer:hover { background: var(--danger); }
</style>
