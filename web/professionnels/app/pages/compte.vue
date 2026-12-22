<script setup lang="ts">
// Le compte vit dans le service Comptes, commun à tous les produits. Ici : relier Telegram, la
// sécurité, et les données de cet espace (les télécharger, les effacer).
useSeoMeta({ title: 'Mon compte', robots: 'noindex' })
const { utilisateur, deconnexion } = useSession()
const { autorise } = useEquipe()
const { telecharger, appeler } = useApiProfessionnels()
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const effacement = ref(false)

async function agir(action: () => Promise<void>) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await action()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
const recuperer = () => agir(() => telecharger('/api/v1/moi/donnees', 'mes-donnees-pro.json'))
const effacer = () => agir(async () => {
  await appeler('/api/v1/moi/donnees', { method: 'DELETE' })
  effacement.value = false
  message.value = 'Votre fiche, votre diplôme et vos messages sont effacés.'
})
async function sortir() {
  await deconnexion()
  await navigateTo('/')
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte>
      <h1>Mon compte</h1>
      <div v-if="utilisateur" class="carte bloc">
        <p><strong>{{ utilisateur.nom }}</strong><br>{{ formaterTelephone(utilisateur.telephone) }}</p>
        <CharteBoutonDeconnexion @confirmer="sortir" />
      </div>
      <section class="carte bloc" aria-labelledby="titre-telegram">
        <h2 id="titre-telegram">Telegram</h2>
        <p>Reliez votre compte pour savoir quand votre diplôme est vérifié, et recevoir les alertes que vous avez choisies.</p>
        <CharteTelegram />
      </section>
      <section v-if="autorise" class="carte bloc" aria-labelledby="titre-code">
        <h2 id="titre-code">Second code de connexion</h2>
        <CharteSecondFacteur />
      </section>
      <section class="carte bloc" aria-labelledby="titre-donnees">
        <h2 id="titre-donnees">Mes données professionnelles</h2>
        <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <p><NuxtLink to="/confidentialite">Ce que nous gardons, et qui voit quoi</NuxtLink></p>
        <div v-if="!effacement" class="boutons">
          <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="recuperer">Télécharger mes données</button>
          <button type="button" class="bouton bouton-discret danger" @click="effacement = true">Effacer mes données</button>
        </div>
        <div v-else role="alert">
          <p>Votre fiche, les photos de votre diplôme et vos messages seront effacés pour toujours, et l'espace privé se fermera. Une annonce publiée reste, sans votre nom. Votre compte Yasal reste ouvert.</p>
          <div class="boutons">
            <button type="button" class="bouton effacer" :disabled="envoi" @click="effacer">Effacer définitivement</button>
            <button type="button" class="bouton bouton-discret" @click="effacement = false">Annuler</button>
          </div>
        </div>
      </section>
    </AccesCompte>
  </section>
</template>

<style scoped>
.effacer, .effacer:hover { background: var(--danger); }
</style>
