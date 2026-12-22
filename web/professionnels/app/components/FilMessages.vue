<script setup lang="ts">
import type { Message } from '~/types/professionnels'

// Le canal, pour un professionnel et pour un modérateur (`equipe`) : lire, écrire, retirer,
// signaler. Les plus récents en haut.
const props = defineProps<{ equipe?: boolean }>()
const base = props.equipe ? '/api/v1/equipe/canal' : '/api/v1/canal'
const PAR_PAGE = 50
const { appeler } = useApiProfessionnels()
const messages = ref<Message[]>([])
const signales = ref<Message[]>([])
const suite = ref(false)
const texte = ref('')
const question = ref('')
const { erreur, message: annonce, envoi, charge, agir, ouvrir } = useActions(async () => {
  const [recus, alertes] = await Promise.all([
    appeler<Message[]>(base),
    props.equipe ? appeler<Message[]>(`${base}/signales`) : Promise.resolve([]),
  ])
  messages.value = recus
  signales.value = alertes
  suite.value = recus.length === PAR_PAGE
})
onMounted(ouvrir)

async function ecrire() {
  const reussi = await agir(async () => {
    await appeler(base, { method: 'POST', body: { texte: texte.value } })
  })
  if (reussi) texte.value = ''
}
async function plus() {
  try {
    const recus = await appeler<Message[]>(base, { query: { avant: messages.value.at(-1)!.id } })
    messages.value.push(...recus)
    suite.value = recus.length === PAR_PAGE
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
const faire = (m: Message, action: 'retirer' | 'signaler' | 'garder') => agir(async () => {
  question.value = ''
  if (action === 'retirer') await appeler(`${base}/${m.id}`, { method: 'DELETE' })
  else await appeler(`${base}/${m.id}/${action === 'garder' ? 'garde' : 'signalement'}`, { method: 'POST' })
  return { retirer: 'Message retiré.', signaler: 'Merci. Les modérateurs vont le lire.', garder: 'Message gardé.' }[action]
})
</script>

<template>
  <div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="annonce" class="alerte alerte-succes" role="status">{{ annonce }}</div>
    <template v-if="charge">
      <section v-if="signales.length" class="carte bloc" aria-labelledby="titre-signales">
        <h2 id="titre-signales">Messages signalés</h2>
        <ul class="liste-simple">
          <li v-for="m in signales" :key="m.id">
            <p class="texte-libre"><strong>{{ m.auteur }}</strong> : {{ m.texte }}</p>
            <div class="boutons">
              <button type="button" class="bouton" :disabled="envoi" @click="faire(m, 'retirer')">Retirer ce message</button>
              <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="faire(m, 'garder')">Le garder</button>
            </div>
          </li>
        </ul>
      </section>
      <form class="carte bloc" @submit.prevent="ecrire">
        <div class="champ">
          <label for="texte">{{ equipe ? 'Écrire au nom de l\'équipe' : 'Votre message' }}</label>
          <textarea id="texte" v-model="texte" rows="3" maxlength="2000" required />
          <span class="aide">Jamais d'information sur un patient, même sans son nom.</span>
        </div>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi || !texte.trim()">Envoyer</button>
          <button type="button" class="bouton bouton-discret" :disabled="envoi" @click="ouvrir">Voir les nouveaux messages</button>
        </div>
      </form>
      <p v-if="!messages.length">Aucun message pour le moment. Écrivez le premier.</p>
      <ol class="liste-simple fil">
        <li v-for="m in messages" :key="m.id" class="carte" :class="{ equipe: m.equipe }">
          <p class="aide"><strong>{{ m.auteur }}</strong><template v-if="m.metier"> · {{ nomMetier(m.metier) }}</template> · {{ formaterDateHeure(m.cree_le) }}</p>
          <p v-if="m.retire" class="aide">Message retiré.</p>
          <template v-else>
            <p class="texte-libre">{{ m.texte }}</p>
            <div v-if="question === m.id" class="boutons" role="alert">
              {{ m.le_mien || equipe ? 'Retirer ce message pour tous ?' : 'Signaler ce message aux modérateurs ?' }}
              <button type="button" class="bouton" :disabled="envoi" @click="faire(m, m.le_mien || equipe ? 'retirer' : 'signaler')">Oui</button>
              <button type="button" class="bouton bouton-discret" @click="question = ''">Annuler</button>
            </div>
            <button v-else type="button" class="bouton bouton-discret geste" @click="question = m.id">{{ m.le_mien || equipe ? 'Retirer' : 'Signaler' }}</button>
          </template>
        </li>
      </ol>
      <p v-if="suite"><button type="button" class="bouton bouton-secondaire" @click="plus">Messages plus anciens</button></p>
    </template>
    <p v-else-if="!erreur" class="aide" role="status">Chargement…</p>
  </div>
</template>

<style scoped>
.fil li { padding: 14px 18px; }
.fil li.equipe { border-left: 5px solid var(--primaire); }
.fil p { margin: 0 0 6px; }
.geste { min-height: 36px; margin-left: -0.6em; font-size: 0.9rem; }
.fil + p { margin-top: 16px; }
</style>
