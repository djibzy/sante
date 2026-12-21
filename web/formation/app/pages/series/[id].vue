<script setup lang="ts">
import type { Avancement } from '~/types/formation'

// Passer une série. Le serveur choisit la question et tient l'heure : le compte à rebours affiché
// n'est qu'un reflet, recalé à chaque question. À zéro, ce qui est coché part tout seul.
useSeoMeta({ title: 'Exercice', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const etape = ref<Avancement | null>(null)
const coches = ref<number[]>([])
const erreur = ref('')
const envoi = ref(false)
const restant = ref<number | null>(null)
const titre = ref<HTMLElement | null>(null)
let limite = 0
let minuteur: ReturnType<typeof setInterval> | undefined

const estQuiz = computed(() => etape.value?.serie.type === 'quiz')
const pressant = computed(() => restant.value !== null && restant.value <= 10)
// Annoncé aux lecteurs d'écran à 10 secondes seulement, pas à chaque seconde.
const annonce = computed(() => (pressant.value ? 'Il reste moins de 10 secondes' : ''))

function arreter() {
  clearInterval(minuteur)
  minuteur = undefined
}

async function recevoir(suite: Avancement) {
  const change = suite.question?.id !== etape.value?.question?.id
  etape.value = suite
  if (change) coches.value = []
  arreter()
  restant.value = null
  const secondes = suite.question?.secondes_restantes ?? null
  if (secondes !== null) {
    limite = performance.now() + secondes * 1000
    battre()
    minuteur = setInterval(battre, 250)
  }
  await nextTick()
  titre.value?.focus()
}

function battre() {
  restant.value = Math.max(0, Math.ceil((limite - performance.now()) / 1000))
  if (restant.value === 0 && !envoi.value) {
    arreter()
    repondre()
  }
}

async function agir(action: () => Promise<Avancement>) {
  erreur.value = ''
  envoi.value = true
  try {
    await recevoir(await action())
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}

const ouvrir = (recommencer = false) => agir(() =>
  appeler<Avancement>(`/api/v1/series/${id}/passage`, { method: 'POST', query: recommencer ? { recommencer: true } : {} }))

function repondre() {
  const question = etape.value?.question
  if (!question || envoi.value) return
  return agir(() => appeler<Avancement>(`/api/v1/series/${id}/reponses`, {
    method: 'POST', body: { question_id: question.id, choix: [...coches.value] },
  }))
}

function cocher(i: number) {
  if (!etape.value?.question?.plusieurs) coches.value = [i]
  else coches.value = coches.value.includes(i) ? coches.value.filter(c => c !== i) : [...coches.value, i]
}

// Le téléphone s'est endormi, ou l'onglet est resté derrière : on redemande où l'on en est.
function auRetour() {
  if (document.visibilityState === 'visible' && etape.value?.question && estQuiz.value && !envoi.value) ouvrir()
}
onMounted(() => document.addEventListener('visibilitychange', auRetour))
onBeforeUnmount(() => {
  document.removeEventListener('visibilitychange', auRetour)
  arreter()
})
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="ouvrir()">
      <p v-if="!etape && !erreur" class="aide" role="status">Chargement…</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">
        <p>{{ erreur }}</p>
        <div class="boutons">
          <button v-if="etape" type="button" class="bouton" @click="ouvrir()">Reprendre</button>
          <NuxtLink to="/espace" class="bouton bouton-discret">Retour à mon espace</NuxtLink>
        </div>
      </div>

      <template v-if="etape">
        <div class="entete-page">
          <h1>{{ etape.serie.titre }}</h1>
          <span v-if="restant !== null" class="temps" :class="{ pressant }" role="timer">{{ restant }} s</span>
        </div>
        <span class="visuellement-cache" role="status">{{ annonce }}</span>
        <progress v-if="!etape.terminee" :value="etape.faites" :max="etape.total" :aria-label="`${etape.faites} questions faites sur ${etape.total}`" />

        <form v-if="etape.question" class="carte bloc" @submit.prevent="repondre">
          <p class="aide">Question {{ etape.question.rang }} sur {{ etape.total }}</p>
          <p v-if="etape.serie.consigne && etape.question.rang === 1">{{ etape.serie.consigne }}</p>
          <fieldset>
            <legend ref="titre" tabindex="-1">{{ etape.question.enonce }}</legend>
            <p v-if="etape.question.plusieurs" class="aide">Plusieurs réponses sont bonnes : cochez-les toutes.</p>
            <label v-for="(texte, i) in etape.question.choix" :key="`${etape.question.id}-${i}`" class="reponse" :class="{ cochee: coches.includes(i) }">
              <input :type="etape.question.plusieurs ? 'checkbox' : 'radio'" name="choix" :checked="coches.includes(i)" @change="cocher(i)">
              <span>{{ texte }}</span>
            </label>
          </fieldset>
          <button type="submit" class="bouton bouton-large" :disabled="envoi || !coches.length">Valider ma réponse</button>
          <p v-if="estQuiz" class="aide note">Une réponse validée ne se change plus.</p>
        </form>

        <div v-else-if="etape.correction" class="carte bloc">
          <CorrectionQuestion :correction="etape.correction" />
          <button v-if="!etape.terminee" type="button" class="bouton bouton-large" :disabled="envoi" @click="ouvrir()">Question suivante</button>
        </div>

        <div v-if="etape.terminee" class="carte bloc fin">
          <h2 ref="titre" tabindex="-1">{{ etape.score === null ? 'Vos réponses sont envoyées' : `Votre note : ${etape.score} sur ${etape.total}` }}</h2>
          <p v-if="etape.score === null && etape.serie.ferme_le">
            La correction et le classement s'ouvriront à la fermeture du quiz, le {{ formaterDateHeure(etape.serie.ferme_le) }}.
          </p>
          <div class="boutons">
            <button v-if="!estQuiz" type="button" class="bouton" :disabled="envoi" @click="ouvrir(true)">Refaire l'exercice</button>
            <NuxtLink v-if="etape.score !== null" :to="`/resultat/${id}`" class="bouton bouton-secondaire">Toute la correction</NuxtLink>
            <NuxtLink to="/espace" class="bouton" :class="{ 'bouton-discret': !estQuiz }">Retour à mon espace</NuxtLink>
          </div>
        </div>
      </template>
    </AccesCompte>
  </section>
</template>

<style scoped>
.temps { font-size: 1.4rem; font-weight: 750; font-variant-numeric: tabular-nums; padding: 2px 14px; border-radius: 999px; background: var(--primaire-clair); color: var(--primaire-fonce); }
.temps.pressant { background: var(--danger-clair); color: var(--danger); }
progress { width: 100%; height: 8px; margin-bottom: 14px; accent-color: var(--primaire); display: block; }
fieldset { border: 0; margin: 0 0 14px; padding: 0; min-width: 0; display: grid; gap: 8px; }
legend { padding: 0; margin-bottom: 12px; font-size: 1.2rem; font-weight: 650; line-height: 1.35; }
legend:focus, .fin h2:focus { outline: none; }
.reponse { display: flex; gap: 12px; align-items: center; min-height: 52px; padding: 10px 14px; border: 1.5px solid var(--bordure); border-radius: 12px; cursor: pointer; }
.reponse input { width: 22px; height: 22px; flex-shrink: 0; margin: 0; accent-color: var(--primaire); }
.reponse.cochee { border-color: var(--primaire); background: var(--primaire-clair); }
.reponse:focus-within { outline: 3px solid var(--accent); outline-offset: 2px; }
.note { margin: 10px 0 0; text-align: center; }
.fin h2 { margin-top: 0; }
</style>
