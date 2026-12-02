<script setup lang="ts">
import type { CleSecondFacteur } from '../composables/useSession'

// « Mon compte » : activer ou retirer le second code de connexion. En plus du mot de passe, la
// connexion demande alors le code à six chiffres d'une application d'authentification installée
// sur le téléphone ; elle marche sans réseau ni SMS.
const emit = defineEmits<{ change: [] }>()
const { utilisateur, preparerSecondFacteur, activerSecondFacteur, retirerSecondFacteur } = useSession()
const actif = computed(() => !!utilisateur.value?.second_facteur_actif)
const etape = ref<'repos' | 'cle' | 'retrait'>('repos')
const cle = ref<CleSecondFacteur | null>(null)
const motDePasse = ref('')
const code = ref('')
const erreur = ref('')
const message = ref('')
const envoi = ref(false)

function revenir() {
  etape.value = 'repos'
  cle.value = null
  motDePasse.value = code.value = erreur.value = ''
}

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

const preparer = () => agir(async () => {
  cle.value = await preparerSecondFacteur(motDePasse.value)
  motDePasse.value = ''
  etape.value = 'cle'
})

const activer = () => agir(async () => {
  await activerSecondFacteur(code.value)
  revenir()
  message.value = 'Second code activé. Il vous sera demandé à chaque connexion ; vos autres appareils ont été déconnectés.'
  emit('change')
})

const retirer = () => agir(async () => {
  await retirerSecondFacteur(motDePasse.value, code.value)
  revenir()
  message.value = 'Second code retiré. La connexion ne demande plus que votre mot de passe.'
  emit('change')
})
</script>

<template>
  <div class="second-facteur">
    <p class="aide">
      En plus de votre mot de passe, la connexion demande un code à 6 chiffres donné par une application
      d'authentification installée sur votre téléphone (Google Authenticator, Microsoft Authenticator, Aegis…).
      Elle marche sans réseau ni SMS. À activer si vous voyez les données d'autres personnes.
    </p>
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>

    <template v-if="actif">
      <p><span class="pastille pastille-succes">Actif</span> Votre compte est protégé par un second code.</p>
      <form v-if="etape === 'retrait'" @submit.prevent="retirer">
        <div class="champ">
          <label for="sf-mot-de-passe">Votre mot de passe</label>
          <input id="sf-mot-de-passe" v-model="motDePasse" type="password" autocomplete="current-password" required>
        </div>
        <CharteChampSecondFacteur v-model="code" identifiant="sf-code" />
        <div class="actions">
          <button type="submit" class="bouton" :disabled="envoi">Retirer le second code</button>
          <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="revenir">Annuler</button>
        </div>
      </form>
      <template v-else>
        <p class="aide">
          Téléphone perdu ou changé ? L'équipe de Yasal Santé peut retirer le second code après avoir vérifié qui vous êtes.
          Avec votre ancien téléphone en main, retirez-le ici, puis activez-le de nouveau sur le nouveau.
        </p>
        <button type="button" class="bouton bouton-secondaire" @click="etape = 'retrait'">Retirer le second code…</button>
      </template>
    </template>

    <form v-else-if="etape === 'cle' && cle" @submit.prevent="activer">
      <ol class="etapes">
        <li>Installez une application d'authentification sur votre téléphone, si vous n'en avez pas.</li>
        <li>
          Dans l'application, ajoutez un compte : scannez ce code, ou
          <a :href="cle.lien">ouvrez l'application depuis ce téléphone</a>, ou recopiez la clé.
          <img class="qr" :src="cle.qr" width="212" height="212" alt="Code QR à scanner avec l'application d'authentification">
          <span class="cle" translate="no">{{ cle.cle }}</span>
        </li>
        <li>Saisissez le code à 6 chiffres que l'application affiche.</li>
      </ol>
      <p class="alerte alerte-info" role="note">Cette clé ne sera plus montrée. Ne la partagez avec personne et ne la photographiez pas.</p>
      <CharteChampSecondFacteur v-model="code" identifiant="sf-code" aide="Le code change toutes les 30 secondes." />
      <div class="actions">
        <button type="submit" class="bouton" :disabled="envoi">Activer le second code</button>
        <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="revenir">Annuler</button>
      </div>
    </form>

    <form v-else @submit.prevent="preparer">
      <div class="champ">
        <label for="sf-mot-de-passe">Votre mot de passe</label>
        <input id="sf-mot-de-passe" v-model="motDePasse" type="password" autocomplete="current-password" required>
        <span class="aide">Demandé pour préparer le second code. Rien ne change tant que vous n'avez pas saisi un premier code.</span>
      </div>
      <button type="submit" class="bouton" :disabled="envoi">Préparer le second code</button>
    </form>
  </div>
</template>

<style scoped>
.second-facteur { display: grid; gap: 4px; }
.second-facteur form { display: grid; gap: 4px; max-width: 460px; }
.second-facteur p { margin: 0 0 8px; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; }
.etapes { margin: 0 0 8px; padding-left: 1.2em; display: grid; gap: 8px; }
.qr { display: block; margin: 10px 0 6px; background: #fff; border: 1px solid var(--bordure); border-radius: 8px; }
.cle { display: block; font-family: ui-monospace, 'Cascadia Mono', Menlo, Consolas, monospace; font-size: 1.05rem; letter-spacing: 0.04em; overflow-wrap: anywhere; user-select: all; }
</style>
