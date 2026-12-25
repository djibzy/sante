<script setup lang="ts">
import type { CopieExamen } from '~/types/formation'

// L'examen blanc : toute la copie sur une page, une seule durée. Chaque réponse part aussitôt et
// peut changer jusqu'à la remise. Sans réseau, elle attend ici et repart seule.
useSeoMeta({ title: 'Examen blanc', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const copie = ref<CopieExamen | null>(null)
const enAttente = ref<Record<string, number[]>>({}) // réponses pas encore reçues par le serveur
const erreur = ref('')
const horsLigne = ref(false)
const envoi = ref(false)
const confirmer = ref(false)
const restant = ref(0)
const titre = ref<HTMLElement | null>(null)
let limite = 0
let minuteur: ReturnType<typeof setInterval> | undefined
let vidage: Promise<boolean> | null = null
let dernierEssai = 0

const faites = computed(() => copie.value?.questions.filter(q => q.choisis.length).length ?? 0)
const manquantes = computed(() => (copie.value?.total ?? 0) - faites.value)
const pressant = computed(() => restant.value <= 60)
const annonce = computed(() => (copie.value && !copie.value.terminee && pressant.value ? 'Il reste moins d\'une minute' : ''))

function arreter() {
  clearInterval(minuteur)
  minuteur = undefined
}

async function recevoir(suite: CopieExamen) {
  arreter()
  copie.value = suite
  confirmer.value = false
  if (suite.terminee) {
    enAttente.value = {}
    await nextTick()
    titre.value?.focus()
    return
  }
  limite = performance.now() + suite.secondes_restantes * 1000
  battre()
  minuteur = setInterval(battre, 250)
}

function battre() {
  restant.value = Math.max(0, Math.ceil((limite - performance.now()) / 1000))
  if (restant.value === 0) {
    if (envoi.value) return
    arreter()
    auBout()
  } else if (Object.keys(enAttente.value).length && performance.now() - dernierEssai > 5000) vider()
}

async function agir(action: () => Promise<CopieExamen>) {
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
  appeler<CopieExamen>(`/api/v1/series/${id}/examen`, { method: 'POST', query: recommencer ? { recommencer: true } : {} }))

/** Envoie les réponses en attente, une à une ; vrai s'il n'en reste pas. */
function vider(): Promise<boolean> {
  vidage ??= (async () => {
    dernierEssai = performance.now()
    try {
      for (let suite = Object.entries(enAttente.value)[0]; suite; suite = Object.entries(enAttente.value)[0]) {
        const [question, choix] = suite
        try {
          await appeler(`/api/v1/series/${id}/examen/reponses`, { method: 'PUT', body: { question_id: question, choix } })
        } catch (e) {
          if (!estRetiree(e)) throw e
          // Retirée par l'équipe pendant l'examen : elle quitte la copie, le reste continue.
          copie.value!.questions = copie.value!.questions.filter(q => q.id !== question)
          copie.value!.total = copie.value!.questions.length
        }
        // Changée pendant l'envoi : la dernière version reste à envoyer.
        if (enAttente.value[question] === choix) {
          const { [question]: _, ...reste } = enAttente.value
          enAttente.value = reste
        }
      }
      horsLigne.value = false
      return true
    } catch (e) {
      if ((e as { statusCode?: number }).statusCode) {
        // Le serveur a refusé (temps écoulé, accès terminé) : il a le dernier mot.
        enAttente.value = {}
        if (!envoi.value) ouvrir()
      } else horsLigne.value = true
      return false
    } finally {
      vidage = null
    }
  })()
  return vidage
}

function cocher(question: CopieExamen['questions'][number], i: number) {
  question.choisis = !question.plusieurs
    ? [i]
    : question.choisis.includes(i) ? question.choisis.filter(c => c !== i) : [...question.choisis, i]
  enAttente.value = { ...enAttente.value, [question.id]: [...question.choisis] }
  vider()
}

async function rendre() {
  erreur.value = ''
  if (!(await vider())) {
    if (horsLigne.value) erreur.value = 'Pas de réseau : vos dernières réponses ne sont pas encore parties. Réessayez dans un instant.'
    return
  }
  await agir(() => appeler<CopieExamen>(`/api/v1/series/${id}/examen/remise`, { method: 'POST' }))
}

/** L'heure est passée : ce qui restait à envoyer part, puis le serveur rend la copie. */
async function auBout() {
  await vider()
  if (!copie.value?.terminee) await ouvrir()
}

function auRetour() {
  if (document.visibilityState === 'visible' && copie.value && !copie.value.terminee && !envoi.value && !Object.keys(enAttente.value).length) ouvrir()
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
      <p v-if="!copie && !erreur" class="aide" role="status">Chargement…</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">
        <p>{{ erreur }}</p>
        <div class="boutons">
          <button v-if="copie && !minuteur" type="button" class="bouton" @click="ouvrir()">Reprendre</button>
          <NuxtLink v-if="!copie" to="/espace" class="bouton bouton-discret">Retour à mon espace</NuxtLink>
        </div>
      </div>

      <template v-if="copie">
        <h1>{{ copie.serie.titre }}</h1>
        <span class="visuellement-cache" role="status">{{ annonce }}</span>

        <div v-if="copie.terminee" class="carte bloc fin">
          <h2 ref="titre" tabindex="-1">{{ copie.score === null ? 'Votre copie est rendue' : `Votre note : ${copie.score} sur ${copie.total}` }}</h2>
          <p v-if="copie.score === null && copie.serie.ferme_le">La correction s'ouvrira pour tous le {{ formaterDateHeure(copie.serie.ferme_le) }}.</p>
          <p v-else>Les questions que vous avez ratées vous attendent dans la révision.</p>
          <div class="boutons">
            <NuxtLink v-if="copie.score !== null" :to="`/resultat/${id}`" class="bouton">Voir la correction</NuxtLink>
            <button v-if="copie.se_refait" type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="ouvrir(true)">Refaire l'examen</button>
            <NuxtLink to="/espace" class="bouton bouton-discret">Retour à mon espace</NuxtLink>
          </div>
        </div>

        <form v-else @submit.prevent="confirmer = true">
          <div class="barre" :class="{ pressant }">
            <span>{{ faites }} sur {{ copie.total }} faites</span>
            <strong role="timer">{{ formaterCompte(restant) }}</strong>
          </div>
          <p v-if="horsLigne" class="alerte alerte-info" role="status">Pas de réseau. Continuez : vos réponses partiront dès qu'il revient. Gardez cette page ouverte.</p>
          <p v-if="copie.serie.consigne" class="consigne">{{ copie.serie.consigne }}</p>
          <p class="aide">Vos réponses s'enregistrent toutes seules. Vous pouvez les changer jusqu'à la remise.</p>

          <fieldset v-for="(q, n) in copie.questions" :key="q.id" class="carte bloc">
            <legend class="visuellement-cache">Question {{ n + 1 }} : {{ q.enonce }}</legend>
            <p class="aide" aria-hidden="true">Question {{ n + 1 }}</p>
            <ContexteQuestion :question="q" :sans-cas="n > 0 && copie.questions[n - 1]!.cas === q.cas" />
            <p class="enonce" aria-hidden="true">{{ q.enonce }}</p>
            <p v-if="q.plusieurs" class="aide">Plusieurs réponses sont bonnes : cochez-les toutes.</p>
            <OptionsReponse :question="q" :coches="q.choisis" @cocher="cocher(q, $event)" />
          </fieldset>

          <div v-if="confirmer" class="carte bloc" role="alert">
            <p>{{ manquantes ? `Il reste ${compter(manquantes, 'question')} sans réponse.` : 'Vous avez répondu à tout.' }} Une copie rendue ne se change plus. La rendre ?</p>
            <div class="boutons">
              <button type="button" class="bouton" :disabled="envoi" @click="rendre">Oui, rendre ma copie</button>
              <button type="button" class="bouton bouton-discret" @click="confirmer = false">Continuer l'examen</button>
            </div>
          </div>
          <button v-else type="submit" class="bouton bouton-large">Rendre ma copie</button>
        </form>
      </template>
    </AccesCompte>
  </section>
</template>

<style scoped>
.barre { position: sticky; top: 66px; z-index: 5; display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 14px; padding: 8px 16px; border-radius: 999px; background: var(--primaire-clair); color: var(--primaire-fonce); font-weight: 650; box-shadow: var(--ombre); }
.barre strong { font-size: 1.25rem; font-variant-numeric: tabular-nums; }
.barre.pressant { background: var(--danger-clair); color: var(--danger); }
.consigne { white-space: pre-line; }
fieldset { min-width: 0; margin-inline: 0; }
fieldset p { margin: 0 0 8px; }
.enonce { font-size: 1.12rem; font-weight: 650; line-height: 1.35; }
.fin h2 { margin-top: 0; }
.fin h2:focus { outline: none; }
</style>
