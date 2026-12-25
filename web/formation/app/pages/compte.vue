<script setup lang="ts">
import type { Inscription } from '~/types/formation'

// Le compte vit dans le service Comptes, commun à tous les produits. Ici : relier Telegram, la
// sécurité, et les données de Formation (les télécharger, les effacer).
useSeoMeta({ title: 'Mon compte', robots: 'noindex' })
const { utilisateur, deconnexion } = useSession()
const { autorise } = useEquipe()
const { telecharger, appeler } = useApiFormation()
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const effacement = ref(false)
const { vider } = useHorsLigne()
const inscriptions = ref<Inscription[]>([])
const suivies = computed(() => inscriptions.value.filter(i => i.statut === 'acceptee' && !i.archivee))
const perdus = computed(() => inscriptions.value.filter(i => i.promotion.genre === 'pack' && i.acces === 'ouvert' && i.expire_le))
async function charger() {
  try {
    inscriptions.value = await appeler<Inscription[]>('/api/v1/inscriptions')
  } catch { /* le reste du compte marche sans elles */ }
}
const relancer = (i: Inscription, relances: boolean) => agir(async () => {
  try {
    await appeler(`/api/v1/inscriptions/${i.id}`, { method: 'PATCH', body: { relances } })
  } finally {
    await charger()
  }
})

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
const recuperer = () => agir(() => telecharger('/api/v1/moi/donnees', 'mes-donnees-formation.json'))
const effacer = () => agir(async () => {
  await appeler('/api/v1/moi/donnees', { method: 'DELETE' })
  effacement.value = false
  vider()
  await charger()
  message.value = 'Vos inscriptions, vos réponses et vos notes sont effacées.'
})
async function sortir() {
  await deconnexion()
  vider() // le téléphone peut servir à un autre
  await navigateTo('/')
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="charger">
      <h1>Mon compte</h1>
      <div v-if="utilisateur" class="carte bloc">
        <p><strong>{{ utilisateur.nom }}</strong><br>{{ formaterTelephone(utilisateur.telephone) }}</p>
        <CharteBoutonDeconnexion @confirmer="sortir" />
      </div>
      <section class="carte bloc" aria-labelledby="titre-telegram">
        <h2 id="titre-telegram">Telegram</h2>
        <p>Reliez votre compte pour être prévenu quand un exercice ou un quiz est publié.</p>
        <CharteTelegram />
        <template v-if="suivies.length">
          <h3>Un rappel quand je m'arrête</h3>
          <p class="aide">Après sept jours sans exercice, le bot vous écrit une fois.</p>
          <label v-for="i in suivies" :key="i.id" class="case">
            <input type="checkbox" :checked="i.relances" :disabled="envoi" @change="relancer(i, ($event.target as HTMLInputElement).checked)">
            <span>{{ nomPromotion(i.promotion) }}</span>
          </label>
        </template>
      </section>
      <section v-if="autorise" class="carte bloc" aria-labelledby="titre-code">
        <h2 id="titre-code">Second code de connexion</h2>
        <CharteSecondFacteur />
      </section>
      <section class="carte bloc" aria-labelledby="titre-donnees">
        <h2 id="titre-donnees">Mes données de Formation</h2>
        <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <p><NuxtLink to="/confidentialite">Ce que Formation garde, et qui voit quoi</NuxtLink></p>
        <div v-if="!effacement" class="boutons">
          <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="recuperer">Télécharger mes données</button>
          <button type="button" class="bouton bouton-discret danger" @click="effacement = true">Effacer mes données</button>
        </div>
        <div v-else role="alert">
          <div v-if="perdus.length" class="perdu">
            <p v-for="i in perdus" :key="i.id">Vous perdrez « {{ i.promotion.titre }} », payé jusqu'au <strong>{{ formaterDate(i.expire_le!) }}</strong>.</p>
          </div>
          <p>Vous quitterez vos promotions. Vos réponses, vos notes et votre place au classement seront effacées pour toujours. {{ perdus.length ? 'Un pack effacé ne se remet pas et ne se rembourse pas automatiquement.' : '' }} Votre compte Yasal reste ouvert.</p>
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
.perdu { margin-bottom: 14px; padding: 14px 16px; border: 2px solid var(--danger); border-radius: 10px; font-size: 1.3rem; line-height: 1.35; }
.perdu p { margin: 0; }
.perdu p + p { margin-top: 8px; }
.perdu strong { color: var(--danger); }
.effacer, .effacer:hover { background: var(--danger); }
</style>
