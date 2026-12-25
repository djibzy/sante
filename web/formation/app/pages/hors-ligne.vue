<script setup lang="ts">
import type { Correction, PaquetHorsLigne } from '~/types/formation'

// Les exercices gardés sur le téléphone. Cette page s'ouvre sans réseau, donc sans demander de
// connexion : rien de personnel n'y paraît.
useSeoMeta({ title: 'Mes exercices hors ligne', robots: 'noindex' })
const { enLigne, reserve, envoyes, relire, enlever, finir, envoyer, oublier } = useHorsLigne()
const pret = ref(false)
const paquet = ref<PaquetHorsLigne | null>(null)
const rang = ref(0)
const coches = ref<number[]>([])
const correction = ref<Correction | null>(null)
const reponses = ref<{ question_id: string, choix: number[] }[]>([])
const justes = ref(0)
const termine = ref(false)
const erreur = ref('')
const titre = ref<HTMLElement | null>(null)
const question = computed(() => paquet.value?.questions[rang.value] ?? null)
const posee = computed(() => question.value && {
  id: question.value.question_id, choix: question.value.choix, plusieurs: question.value.bonnes.length > 1,
})
onMounted(() => { relire(); pret.value = true })

async function commencer(p: PaquetHorsLigne) {
  erreur.value = ''
  paquet.value = p
  rang.value = justes.value = 0
  coches.value = []
  reponses.value = []
  correction.value = null
  termine.value = false
  await nextTick()
  titre.value?.focus()
}
function cocher(i: number) {
  if (!posee.value?.plusieurs) coches.value = [i]
  else coches.value = coches.value.includes(i) ? coches.value.filter(c => c !== i) : [...coches.value, i]
}
function repondre() {
  const q = question.value!
  correction.value = corrigerIci(q, [...coches.value])
  if (correction.value.correcte) justes.value++
  reponses.value.push({ question_id: q.question_id, choix: [...coches.value] })
}
async function suivante() {
  coches.value = []
  correction.value = null
  if (rang.value + 1 < paquet.value!.questions.length) rang.value++
  else {
    termine.value = true
    try {
      void finir(paquet.value!, reponses.value)
    } catch {
      erreur.value = 'Ce téléphone n\'a plus de place : vos réponses n\'ont pas pu être gardées.'
    }
  }
  await nextTick()
  titre.value?.focus()
}
</script>

<template>
  <section class="conteneur etroit">
    <template v-if="paquet">
      <h1>{{ paquet.serie.titre }}</h1>
      <div v-if="termine" class="carte bloc">
        <h2 ref="titre" tabindex="-1">{{ justes }} sur {{ paquet.questions.length }}</h2>
        <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
        <p v-else-if="reserve.envois.some(e => e.serie === paquet!.serie.id)" role="status">Vos réponses sont gardées sur ce téléphone. Elles partiront au retour du réseau.</p>
        <p v-else role="status">Vos réponses sont envoyées.</p>
        <div class="boutons">
          <button type="button" class="bouton" @click="paquet = null">Mes exercices gardés</button>
          <button type="button" class="bouton bouton-secondaire" @click="commencer(paquet)">Refaire</button>
        </div>
      </div>
      <template v-else-if="question && posee">
        <progress :value="rang" :max="paquet.questions.length" :aria-label="`${rang} questions faites sur ${paquet.questions.length}`" />
        <div v-if="correction" class="carte bloc">
          <CorrectionQuestion :correction="correction" :image="question.image" hors-ligne />
          <p v-if="question.audio_id || question.audio_bambara_id || question.fiche" class="aide">L'explication parlée et la fiche de cours s'ouvrent avec du réseau, dans la correction de cet exercice.</p>
          <button type="button" class="bouton bouton-large" @click="suivante">{{ rang + 1 < paquet.questions.length ? 'Question suivante' : 'Terminer' }}</button>
        </div>
        <form v-else class="carte bloc" @submit.prevent="repondre">
          <p class="aide">Question {{ rang + 1 }} sur {{ paquet.questions.length }}</p>
          <p v-if="paquet.serie.consigne && !rang">{{ paquet.serie.consigne }}</p>
          <ContexteQuestion :question="question" :image="question.image" />
          <fieldset>
            <legend ref="titre" tabindex="-1">{{ question.enonce }}</legend>
            <p v-if="posee.plusieurs" class="aide">Plusieurs réponses sont bonnes : cochez-les toutes.</p>
            <OptionsReponse :question="posee" :coches="coches" @cocher="cocher" />
          </fieldset>
          <button type="submit" class="bouton bouton-large" :disabled="!coches.length">Valider ma réponse</button>
        </form>
        <p><button type="button" class="bouton bouton-discret" @click="paquet = null">Arrêter cet exercice</button></p>
      </template>
    </template>

    <template v-else>
      <h1>Mes exercices hors ligne</h1>
      <p v-if="!enLigne" class="alerte alerte-info" role="status">Vous êtes hors ligne. Les exercices gardés ici marchent quand même.</p>
      <p v-for="t in envoyes" :key="t" class="alerte alerte-succes" role="status">Vos réponses à « {{ t }} » sont envoyées.</p>
      <div v-for="e in reserve.envois" :key="e.envoi_id" class="alerte" :class="e.refus ? 'alerte-erreur' : 'alerte-info'">
        <template v-if="e.refus">Vos réponses à « {{ e.titre }} » n'ont pas été acceptées : {{ e.refus }} <button type="button" class="bouton bouton-discret" @click="oublier(e.envoi_id)">Compris</button></template>
        <template v-else>Vos réponses à « {{ e.titre }} » attendent le réseau. <button v-if="enLigne" type="button" class="bouton bouton-discret" @click="envoyer">Envoyer maintenant</button></template>
      </div>
      <template v-if="pret">
        <p v-if="!reserve.gardes.length">Aucun exercice gardé. Dans votre espace, touchez « Garder hors ligne » à côté d'un exercice : il s'ouvrira ici, même sans réseau.</p>
        <ul class="gardes">
          <li v-for="g in reserve.gardes" :key="g.paquet.serie.id" class="carte">
            <span><strong>{{ g.paquet.serie.titre }}</strong><br><span class="aide">{{ compter(g.paquet.questions.length, 'question') }} · gardé le {{ formaterDate(g.le) }}</span></span>
            <span class="boutons">
              <button type="button" class="bouton" :aria-label="`Commencer « ${g.paquet.serie.titre} »`" @click="commencer(g.paquet)">Commencer</button>
              <button type="button" class="bouton bouton-discret danger" :aria-label="`Enlever « ${g.paquet.serie.titre} » de ce téléphone`" @click="enlever(g.paquet.serie.id)">Enlever</button>
            </span>
          </li>
        </ul>
      </template>
      <p><NuxtLink to="/espace">Retour à mon espace</NuxtLink></p>
    </template>
  </section>
</template>

<style scoped>
.gardes { list-style: none; margin: 0 0 16px; padding: 0; display: grid; gap: 10px; }
.gardes li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; padding: 14px 16px; }
progress { width: 100%; height: 8px; margin-bottom: 14px; accent-color: var(--primaire); display: block; }
fieldset { border: 0; margin: 0 0 14px; padding: 0; min-width: 0; display: grid; gap: 8px; }
legend { padding: 0; margin-bottom: 12px; font-size: 1.2rem; font-weight: 650; line-height: 1.35; }
legend:focus, h2:focus { outline: none; }
h2 { margin-top: 0; }
</style>
