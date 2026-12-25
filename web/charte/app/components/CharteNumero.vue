<script setup lang="ts">
import type { EnvoiNumero, EtatNumero } from '../composables/useSession'

// Confirmer son numéro, ou en changer : un code reçu par SMS, ou le numéro que Telegram partage
// lui-même avec le bot. Un numéro ne change qu'une fois le nouveau prouvé.
const emit = defineEmits<{ confirme: [] }>()
const { etatNumero, demanderNumero, confirmerNumero, rafraichir } = useSession()
const etat = ref<EtatNumero | null>(null)
const etape = ref<'repos' | 'changer' | 'preuve'>('repos')
const envoi = ref<EnvoiNumero | null>(null)
const nouveau = ref('')
const motDePasse = ref('')
const secondFacteur = ref('')
const codeDemande = ref(false)
const code = ref('')
const erreur = ref('')
const message = ref('')
const attente = ref(false)
const possible = computed(() => !!etat.value && (etat.value.par_sms || etat.value.par_telegram))

async function agir(action: () => Promise<void>) {
  erreur.value = message.value = ''
  attente.value = true
  try {
    await action()
  } catch (e) {
    const attendu = secondFacteurAttendu(e)
    if (attendu) codeDemande.value = true
    if (attendu !== 'requis') erreur.value = messageErreur(e)
  } finally {
    attente.value = false
  }
}
function revenir() {
  etape.value = 'repos'
  nouveau.value = motDePasse.value = secondFacteur.value = code.value = erreur.value = ''
  codeDemande.value = false
}
const demander = (numero: string) => agir(async () => {
  envoi.value = await demanderNumero(numero, motDePasse.value, codeDemande.value ? secondFacteur.value : '')
  motDePasse.value = secondFacteur.value = ''
  etape.value = 'preuve'
})
async function fini() {
  etat.value = await etatNumero()
  revenir()
  message.value = 'C\'est fait : votre numéro est confirmé.'
  emit('confirme')
}
const valider = () => agir(async () => {
  await confirmerNumero(code.value)
  await fini()
})
/** Le bot a confirmé de son côté : on relit le compte. */
const verifier = () => agir(async () => {
  const vu = await etatNumero()
  if (!vu.confirme || vu.telephone !== envoi.value?.telephone) {
    erreur.value = 'Pas encore confirmé. Dans Telegram, avez-vous appuyé sur « Partager mon numéro » ?'
    return
  }
  await rafraichir()
  await fini()
})
onMounted(() => agir(async () => { etat.value = await etatNumero() }))
</script>

<template>
  <div class="numero">
    <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!etat && !erreur" class="aide">Chargement…</p>
    <template v-else-if="etat">
      <template v-if="etape === 'repos'">
        <p>
          <strong>{{ formaterTelephone(etat.telephone) }}</strong>
          <span class="pastille" :class="etat.confirme ? 'pastille-succes' : 'pastille-attente'">{{ etat.confirme ? 'Confirmé' : 'Pas encore confirmé' }}</span>
        </p>
        <p v-if="!possible" class="aide">Pour changer de numéro, écrivez à l'équipe : elle le fera après avoir vérifié qui vous êtes.</p>
        <template v-else>
          <p v-if="!etat.confirme" class="aide">Confirmez-le pour retrouver votre compte si vous oubliez votre mot de passe.</p>
          <div class="actions">
            <button v-if="!etat.confirme" type="button" class="bouton" :disabled="attente" @click="demander(etat.telephone)">Confirmer ce numéro</button>
            <button type="button" class="bouton bouton-secondaire" @click="etape = 'changer'">Changer de numéro</button>
          </div>
        </template>
      </template>

      <form v-else-if="etape === 'changer'" @submit.prevent="demander(nouveau)">
        <div class="champ">
          <label for="nouveau-numero">Nouveau numéro</label>
          <input id="nouveau-numero" v-model="nouveau" type="tel" inputmode="tel" autocomplete="tel" placeholder="76 12 34 56" required>
          <span class="aide">Il ne change qu'une fois confirmé. Vous vous connecterez ensuite avec lui.</span>
        </div>
        <div class="champ">
          <label for="numero-mot-de-passe">Votre mot de passe</label>
          <input id="numero-mot-de-passe" v-model="motDePasse" type="password" autocomplete="current-password" required>
        </div>
        <CharteChampSecondFacteur v-if="codeDemande" v-model="secondFacteur" identifiant="numero-second-facteur" />
        <div class="actions">
          <button type="submit" class="bouton" :disabled="attente">Continuer</button>
          <button type="button" class="bouton bouton-discret" @click="revenir">Annuler</button>
        </div>
      </form>

      <template v-else-if="envoi">
        <form v-if="envoi.par_sms" @submit.prevent="valider">
          <div class="champ">
            <label for="code-numero">Code reçu par SMS au {{ formaterTelephone(envoi.telephone) }}</label>
            <input id="code-numero" v-model="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" placeholder="6 chiffres" required>
            <span class="aide">Valable {{ envoi.minutes }} minutes. Ne le donnez à personne.</span>
          </div>
          <button type="submit" class="bouton" :disabled="attente">Confirmer</button>
        </form>
        <div v-if="envoi.lien_telegram" class="telegram">
          <p v-if="envoi.par_sms"><strong>Ou avec Telegram, sans attendre de SMS</strong></p>
          <ol>
            <li><a :href="envoi.lien_telegram" class="bouton" :class="{ 'bouton-secondaire': envoi.par_sms }" target="_blank" rel="noopener">Ouvrir Telegram</a></li>
            <li>Appuyez sur <strong>Démarrer</strong>, puis sur <strong>Partager mon numéro</strong>.</li>
            <li>Revenez ici et appuyez sur « J'ai terminé ».</li>
          </ol>
          <p class="aide">Votre Telegram doit utiliser le {{ formaterTelephone(envoi.telephone) }}.</p>
          <button type="button" class="bouton bouton-secondaire" :disabled="attente" @click="verifier">J'ai terminé</button>
        </div>
        <div><button type="button" class="bouton bouton-discret" @click="revenir">Annuler</button></div>
      </template>
    </template>
  </div>
</template>

<style scoped>
.numero, .telegram { display: grid; gap: 10px; width: 100%; }
.numero p { margin: 0; }
.pastille { margin-left: 8px; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; }
ol { margin: 0; padding-left: 1.2em; display: grid; gap: 10px; }
</style>
