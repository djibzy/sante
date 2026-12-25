<script setup lang="ts">
import type { QuestionDuSite, QuestionEcrite } from '~/composables/useQuestions'

const { appeler } = useApiBoutique()
const { livres } = await useQuestions()
const BASE = '/api/v1/admin/questions'
const ecrites = ref<QuestionEcrite[]>([])
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
type Saisie = Omit<QuestionEcrite, 'id'>
const vierge = (): Saisie => ({ cle: null, groupe: livres.value[0]?.titre ?? 'Commander', question: '', reponse: '', position: 0, est_visible: true })
const saisie = reactive(vierge())
const corrigee = ref<string | null>(null)
const ouvert = ref(false)

// Une ligne par question : celle du site, avec la version de l'équipe s'il y en a une ; puis les ajouts.
interface Ligne { groupe: string, site: QuestionDuSite | null, ecrite: QuestionEcrite | null }
const lignes = computed<Ligne[]>(() => [
  ...livres.value.flatMap(g => g.questions.map(q => ({ groupe: g.titre, site: q, ecrite: ecrites.value.find(e => e.cle === q.cle) ?? null }))),
  ...ecrites.value.filter(e => !e.cle).map(e => ({ groupe: e.groupe, site: null, ecrite: e })),
])
async function charger() {
  try {
    ecrites.value = await appeler<QuestionEcrite[]>(BASE)
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
async function executer(action: () => Promise<unknown>, fait: string) {
  envoi.value = true
  erreur.value = ''
  message.value = ''
  try {
    await action()
    await Promise.all([charger(), refreshNuxtData('questions-boutique')])
    message.value = fait
    ouvert.value = false
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
async function ouvrir(ligne: Ligne | null) {
  const e = ligne?.ecrite
  corrigee.value = e?.id ?? null
  Object.assign(saisie, vierge(), e
    ? { cle: e.cle, groupe: e.groupe, question: e.question, reponse: e.reponse, position: e.position, est_visible: true }
    : ligne?.site ? { cle: ligne.site.cle, groupe: ligne.groupe, question: ligne.site.q, reponse: ligne.site.r } : {})
  ouvert.value = true
  await nextTick()
  document.getElementById('question')?.focus()
}
const enregistrer = () => executer(() => corrigee.value
  ? appeler(`${BASE}/${corrigee.value}`, { method: 'PUT', body: { ...saisie } })
  : appeler(BASE, { method: 'POST', body: { ...saisie } }), 'Question enregistrée : elle est sur le site.')
function cacher(ligne: Ligne) {
  const e = ligne.ecrite
  const corps = e
    ? { cle: e.cle, groupe: e.groupe, question: e.question, reponse: e.reponse, position: e.position, est_visible: false }
    : { cle: ligne.site!.cle, groupe: ligne.groupe, question: ligne.site!.q, reponse: ligne.site!.r, position: 0, est_visible: false }
  return executer(() => e ? appeler(`${BASE}/${e.id}`, { method: 'PUT', body: corps }) : appeler(BASE, { method: 'POST', body: corps }), 'Question cachée.')
}
const retirer = (e: QuestionEcrite) => executer(() => appeler(`${BASE}/${e.id}`, { method: 'DELETE' }), e.cle ? 'Le texte du site est revenu.' : 'Question retirée.')
onMounted(charger)
</script>

<template>
  <div>
    <p class="aide">Les questions du site suivent vos réglages (acompte, échanges, livraison). Si vous en corrigez une, votre texte reste tel quel : pensez à le relire quand une règle change.</p>
    <p v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</p>
    <p v-if="message" class="alerte alerte-succes" role="status">{{ message }}</p>
    <button v-if="!ouvert" type="button" class="bouton" @click="ouvrir(null)">Ajouter une question</button>
    <form v-else class="carte edition" @submit.prevent="enregistrer">
      <h2>{{ saisie.cle || corrigee ? 'Corriger la question' : 'Nouvelle question' }}</h2>
      <div class="champ">
        <label for="groupe">Rubrique</label>
        <input id="groupe" v-model="saisie.groupe" list="rubriques" required minlength="2" maxlength="60" :readonly="!!saisie.cle">
        <datalist id="rubriques"><option v-for="g in livres" :key="g.titre" :value="g.titre" /></datalist>
      </div>
      <div class="champ"><label for="question">Question</label><input id="question" v-model="saisie.question" required minlength="5" maxlength="200"></div>
      <div class="champ"><label for="reponse">Réponse</label><textarea id="reponse" v-model="saisie.reponse" rows="6" required minlength="2" maxlength="2000" /></div>
      <div class="gestes">
        <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
        <button type="button" class="bouton bouton-discret" @click="ouvert = false">Abandonner</button>
      </div>
    </form>
    <ul class="liste">
      <li v-for="l in lignes" :key="l.site?.cle ?? l.ecrite!.id" class="carte element" :class="{ cachee: l.ecrite && !l.ecrite.est_visible }">
        <div class="quoi">
          <span class="aide">{{ l.groupe }}</span>
          <strong>{{ l.ecrite?.question ?? l.site!.q }}</strong>
          <span class="extrait">{{ l.ecrite?.reponse ?? l.site!.r }}</span>
          <span v-if="l.ecrite" class="pastille" :class="{ 'pastille-attente': !l.ecrite.est_visible }">{{ !l.ecrite.est_visible ? 'Cachée' : l.site ? 'Corrigée par vous' : 'Ajoutée par vous' }}</span>
        </div>
        <div class="gestes">
          <button type="button" class="bouton bouton-secondaire" :aria-label="`Corriger : ${l.ecrite?.question ?? l.site!.q}`" @click="ouvrir(l)">Corriger</button>
          <button v-if="l.ecrite" type="button" class="bouton bouton-discret" :disabled="envoi" :aria-label="`${l.site ? 'Remettre le texte du site' : 'Retirer'} : ${l.ecrite.question}`" @click="retirer(l.ecrite)">{{ l.site ? 'Texte du site' : 'Retirer' }}</button>
          <button v-if="!l.ecrite || l.ecrite.est_visible" type="button" class="bouton bouton-discret" :disabled="envoi" :aria-label="`Cacher : ${l.ecrite?.question ?? l.site!.q}`" @click="cacher(l)">Cacher</button>
        </div>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.liste { list-style: none; margin: 12px 0; padding: 0; display: grid; gap: 8px; }
.element { padding: 12px 16px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px 16px; }
.quoi { flex: 1 1 260px; min-width: 0; display: grid; gap: 2px; justify-items: start; }
.quoi .extrait { color: var(--texte-doux); font-size: 0.92rem; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.gestes { display: flex; flex-wrap: wrap; gap: 6px; }
.cachee .quoi strong { color: var(--texte-doux); }
.edition { padding: 16px; display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; margin: 16px 0; max-width: 760px; }
.edition h2 { margin: 0; font-size: 1.1rem; }
.edition .champ { margin: 0; }
</style>
