<script setup lang="ts">
import type { Discussion, Message } from '~/types/professionnels'

// Le canal, pour un professionnel et pour un modérateur (`equipe`) : des discussions et leurs
// réponses, rangées par salon. Celle où l'on vient d'écrire est en haut.
const props = defineProps<{ equipe?: boolean }>()
const base = props.equipe ? '/api/v1/equipe/canal' : '/api/v1/canal'
const PAR_PAGE = 50
const { appeler } = useApiProfessionnels()
const { relire } = useAttente()
const discussions = ref<Discussion[]>([])
const signales = ref<Message[]>([])
const suite = ref(false)
const salon = ref('') // vide : tous
const cherche = ref('')
const nouveau = reactive({ sujet: '', salon: '', texte: '' })
const reponse = reactive({ a: '', texte: '' })
const filtres = () => ({ ...(salon.value && { salon: salon.value }), ...(cherche.value.trim() && { q: cherche.value.trim() }) })
const { erreur, message: annonce, envoi, charge, agir, ouvrir } = useActions(async () => {
  const [recues, alertes] = await Promise.all([
    appeler<Discussion[]>(base, { query: filtres() }),
    props.equipe ? appeler<Message[]>(`${base}/signales`) : Promise.resolve([]),
  ])
  discussions.value = recues
  signales.value = alertes
  suite.value = recues.length === PAR_PAGE
  if (props.equipe) void relire()
})
onMounted(ouvrir)

async function ecrire() {
  // Écrit dans un autre salon que celui affiché, le message ne se verrait pas.
  const reussi = await agir(async () => {
    await appeler(base, { method: 'POST', body: { ...nouveau } })
    if (salon.value && salon.value !== (nouveau.salon || 'general')) salon.value = ''
    cherche.value = ''
  })
  if (reussi) Object.assign(nouveau, { sujet: '', texte: '' })
}
function preparer(d: Discussion) {
  Object.assign(reponse, { a: d.id, texte: '' })
  void nextTick(() => document.getElementById(`reponse-${d.id}`)?.focus())
}
async function repondre() {
  const reussi = await agir(async () => {
    await appeler(base, { method: 'POST', body: { texte: reponse.texte, reponse_a: reponse.a } })
  })
  if (reussi) Object.assign(reponse, { a: '', texte: '' })
}
async function plus() {
  try {
    const recues = await appeler<Discussion[]>(base, { query: { ...filtres(), avant: discussions.value.at(-1)!.dernier_id } })
    discussions.value.push(...recues)
    suite.value = recues.length === PAR_PAGE
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
const faire = (m: Message, action: 'retirer' | 'signaler' | 'garder') => agir(async () => {
  if (action === 'retirer') await appeler(`${base}/${m.id}`, { method: 'DELETE' })
  else await appeler(`${base}/${m.id}/${action === 'garder' ? 'garde' : 'signalement'}`, { method: 'POST' })
  return { retirer: 'Message retiré.', signaler: 'Merci. Les modérateurs sont prévenus.', garder: 'Message gardé.' }[action]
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
          <textarea id="texte" v-model="nouveau.texte" rows="3" maxlength="2000" required />
          <span class="aide">Jamais d'information sur un patient, même sans son nom.</span>
        </div>
        <div v-if="nouveau.texte" class="grille-champs">
          <div class="champ"><label for="sujet">Sujet (facultatif)</label><input id="sujet" v-model="nouveau.sujet" maxlength="120" placeholder="Pansements"></div>
          <div class="champ"><label for="pour">Pour qui</label><select id="pour" v-model="nouveau.salon"><option value="">Tous les métiers</option><option v-for="(nom, cle) in METIERS" :key="cle" :value="cle">{{ nom }}</option></select></div>
        </div>
        <button type="submit" class="bouton" :disabled="envoi || !nouveau.texte.trim()">Envoyer</button>
      </form>
      <form class="grille-champs filtres" role="search" @submit.prevent="ouvrir">
        <div class="champ">
          <label for="salon">Salon</label>
          <select id="salon" v-model="salon" @change="ouvrir"><option value="">Tous les messages</option><option value="general">Tous les métiers</option><option v-for="(nom, cle) in METIERS" :key="cle" :value="cle">{{ nom }}</option></select>
        </div>
        <div class="champ"><label for="cherche">Chercher</label><input id="cherche" v-model="cherche" type="search" maxlength="80" placeholder="Un mot, un sujet" @search="ouvrir"></div>
        <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Actualiser</button>
      </form>
      <p v-if="!discussions.length" role="status">{{ salon || cherche ? 'Aucun message avec ces choix.' : 'Aucun message pour le moment. Écrivez le premier.' }}</p>
      <ol class="liste-simple fil">
        <li v-for="d in discussions" :key="d.id" class="carte" :class="{ equipe: d.equipe }">
          <p v-if="d.salon || d.sujet" class="tete"><span v-if="d.salon" class="pastille pastille-attente">{{ nomMetier(d.salon) }}</span> <strong>{{ d.sujet }}</strong></p>
          <MessageCanal :message="d" :equipe="equipe" :envoi="envoi" @repondre="preparer(d)" @retirer="faire(d, 'retirer')" @signaler="faire(d, 'signaler')" />
          <ol v-if="d.reponses.length" class="reponses" aria-label="Réponses">
            <li v-for="r in d.reponses" :key="r.id"><MessageCanal :message="r" :equipe="equipe" :envoi="envoi" @repondre="preparer(d)" @retirer="faire(r, 'retirer')" @signaler="faire(r, 'signaler')" /></li>
          </ol>
          <form v-if="reponse.a === d.id" class="repondre" @submit.prevent="repondre">
            <div class="champ"><label :for="`reponse-${d.id}`">Votre réponse</label><textarea :id="`reponse-${d.id}`" v-model="reponse.texte" rows="2" maxlength="2000" required /></div>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi || !reponse.texte.trim()">Répondre</button>
              <button type="button" class="bouton bouton-discret" @click="reponse.a = ''">Annuler</button>
            </div>
          </form>
        </li>
      </ol>
      <p v-if="suite"><button type="button" class="bouton bouton-secondaire" @click="plus">Messages plus anciens</button></p>
    </template>
    <p v-else-if="!erreur" class="aide" role="status">Chargement…</p>
  </div>
</template>

<style scoped>
.filtres { align-items: end; margin: 0 0 12px; }
.filtres .bouton { margin-bottom: 1rem; }
.fil > li { padding: 14px 18px; }
.fil > li.equipe { border-left: 5px solid var(--primaire); }
.tete { margin: 0 0 6px; font-size: 1.05rem; }
.reponses { list-style: none; margin: 10px 0 0; padding: 0 0 0 14px; border-left: 2px solid var(--bordure); display: grid; gap: 10px; }
.repondre { margin-top: 12px; }
.fil + p { margin-top: 16px; }
</style>
