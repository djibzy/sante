<script setup lang="ts">
// « Mon compte » : relier son compte au bot Telegram de Yasal Santé. Les codes « mot de passe
// oublié » y arrivent alors, gratuitement ; les produits peuvent y envoyer des
// rappels et des annonces. Le site donne un lien t.me valable quelques minutes ; Telegram l'ouvre,
// la personne appuie sur « Démarrer », et le bot relie la conversation au compte.
interface EtatTelegram {
  disponible: boolean
  bot: string | null
  relie: boolean
  nom_telegram: string | null
  telephone: string | null
  relie_le: string | null
  sms: boolean
}

const config = useRuntimeConfig()
const { appeler } = useApi(config.public.apiComptes as string)
const etat = ref<EtatTelegram | null>(null)
const lien = ref('')
const minutes = ref(0)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)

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

const charger = () => agir(async () => {
  etat.value = await appeler<EtatTelegram>('/api/v1/auth/telegram')
  if (etat.value.relie) lien.value = ''
})

const demanderLien = () => agir(async () => {
  const reponse = await appeler<{ lien: string, expire_dans_minutes: number }>('/api/v1/auth/telegram/liaison', { method: 'POST' })
  lien.value = reponse.lien
  minutes.value = reponse.expire_dans_minutes
})

async function verifier() {
  await charger()
  if (etat.value && !etat.value.relie) erreur.value = 'Pas encore relié. Dans Telegram, avez-vous appuyé sur « Démarrer » ?'
  else if (etat.value?.relie) message.value = 'C\'est fait : votre compte est relié à Telegram.'
}

const delier = () => agir(async () => {
  await appeler('/api/v1/auth/telegram', { method: 'DELETE' })
  etat.value = await appeler<EtatTelegram>('/api/v1/auth/telegram')
  message.value = `Votre compte n'est plus relié à Telegram. ${etat.value.sms ? 'Vos codes partiront par SMS.' : 'Mot de passe oublié ? Demandez un code à l\'équipe.'}`
})

const depuis = computed(() => etat.value?.relie_le
  ? new Date(etat.value.relie_le).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' })
  : '')

onMounted(charger)
</script>

<template>
  <div class="telegram">
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>

    <p v-if="!etat" class="aide">Chargement…</p>
    <p v-else-if="!etat.disponible" class="aide">Le bot Telegram n'est pas encore installé sur ce site.</p>

    <template v-else-if="etat.relie">
      <p>
        <span class="pastille pastille-succes">Relié</span>
        Votre compte est relié à Telegram : <strong>{{ etat.nom_telegram }}</strong><template v-if="depuis">, depuis le {{ depuis }}</template>.
      </p>
      <p class="aide">
        Vos codes de connexion arrivent dans votre conversation avec @{{ etat.bot }}, ainsi que vos rappels.
        <template v-if="etat.telephone">Vous pouvez aussi vous connecter avec le numéro de ce Telegram, le {{ etat.telephone }}.</template>
        Ce n'est pas votre Telegram ? Déliez-le tout de suite.
      </p>
      <div>
        <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="delier">Délier Telegram</button>
      </div>
    </template>

    <template v-else-if="lien">
      <ol class="etapes">
        <li><a class="bouton" :href="lien" target="_blank" rel="noopener">Ouvrir Telegram</a></li>
        <li>Dans la conversation avec @{{ etat.bot }}, appuyez sur <strong>Démarrer</strong>.</li>
        <li>Revenez ici et appuyez sur « J'ai terminé ».</li>
      </ol>
      <p class="aide">Ce lien vaut {{ minutes }} minutes et ne sert qu'une fois. Ne le donnez à personne : il relie votre compte.</p>
      <div class="actions">
        <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="verifier">J'ai terminé</button>
        <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="lien = ''">Annuler</button>
      </div>
    </template>

    <template v-else>
      <p class="aide">
        Recevez dans Telegram, gratuitement, vos codes de connexion quand vous oubliez votre mot de passe,
        et, si vous êtes bénévole, vos rappels de mission. Il faut avoir Telegram sur ce téléphone ou cet ordinateur.
      </p>
      <div>
        <button type="button" class="bouton" :disabled="envoi" @click="demanderLien">Relier Telegram</button>
      </div>
    </template>
  </div>
</template>

<style scoped>
.telegram { display: grid; gap: 8px; }
.telegram p { margin: 0; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; }
.etapes { margin: 0; padding-left: 1.2em; display: grid; gap: 10px; }
</style>
