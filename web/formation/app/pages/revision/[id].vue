<script setup lang="ts">
import type { Correction, EtatRevision } from '~/types/formation'

// Réviser une question à la fois. Le serveur choisit : d'abord celles à revoir, puis les
// nouvelles. Une question juste revient de plus en plus tard, une question ratée revient vite.
useSeoMeta({ title: 'Réviser', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const chemin = `/api/v1/promotions/${id}/revision`
const etat = ref<EtatRevision | null>(null)
const correction = ref<{ correction: Correction, revoir_le: string } | null>(null)
const coches = ref<number[]>([])
const serie = ref(0) // questions faites depuis l'ouverture de la page
const erreur = ref('')
const envoi = ref(false)
const titre = ref<HTMLElement | null>(null)

async function agir(action: () => Promise<void>) {
  erreur.value = ''
  envoi.value = true
  try {
    await action()
    await nextTick()
    titre.value?.focus()
  } catch (e) {
    erreur.value = messageErreur(e)
  } finally {
    envoi.value = false
  }
}
const suivante = () => agir(async () => {
  etat.value = await appeler<EtatRevision>(chemin)
  correction.value = null
  coches.value = []
})
const repondre = () => agir(async () => {
  correction.value = await appeler(chemin, { method: 'POST', body: { question_id: etat.value!.question!.id, choix: coches.value } })
  serie.value++
})
function cocher(i: number) {
  if (!etat.value?.question?.plusieurs) coches.value = [i]
  else coches.value = coches.value.includes(i) ? coches.value.filter(c => c !== i) : [...coches.value, i]
}
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="suivante">
      <h1>Réviser</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }} <button v-if="etat" type="button" class="bouton bouton-discret" @click="suivante">Passer à la suite</button></div>
      <p v-if="!etat && !erreur" class="aide" role="status">Chargement…</p>
      <template v-if="etat">
        <dl v-if="etat.total" class="compteurs">
          <div><dt>À revoir</dt><dd>{{ etat.a_revoir }}</dd></div>
          <div><dt>Nouvelles</dt><dd>{{ etat.nouvelles }}</dd></div>
          <div><dt>Acquises</dt><dd>{{ etat.acquises }} sur {{ etat.total }}</dd></div>
        </dl>

        <div v-if="correction" ref="titre" tabindex="-1" class="carte bloc">
          <CorrectionQuestion :correction="correction.correction" />
          <p class="aide">Cette question reviendra le {{ formaterDateHeure(correction.revoir_le) }}.</p>
          <button type="button" class="bouton bouton-large" :disabled="envoi" @click="suivante">Question suivante</button>
        </div>
        <form v-else-if="etat.question" class="carte bloc" @submit.prevent="repondre">
          <ContexteQuestion :question="etat.question" />
          <fieldset>
            <legend ref="titre" tabindex="-1">{{ etat.question.enonce }}</legend>
            <p v-if="etat.question.plusieurs" class="aide">Plusieurs réponses sont bonnes : cochez-les toutes.</p>
            <OptionsReponse :question="etat.question" :coches="coches" @cocher="cocher" />
          </fieldset>
          <button type="submit" class="bouton bouton-large" :disabled="envoi || !coches.length">Valider ma réponse</button>
        </form>
        <div v-else class="carte bloc">
          <h2 ref="titre" tabindex="-1">{{ etat.total ? 'Vous êtes à jour' : 'Rien à réviser pour le moment' }}</h2>
          <p v-if="!etat.total">Les questions entrent ici quand un exercice est ouvert, et quand vous avez rendu un examen blanc.</p>
          <p v-else>
            {{ serie ? `${compter(serie, 'question')} aujourd'hui, bravo.` : '' }}
            <template v-if="etat.prochaine_le">La prochaine revient le {{ formaterDateHeure(etat.prochaine_le) }}.</template>
          </p>
        </div>
      </template>
      <p><NuxtLink to="/espace">Retour à mon espace</NuxtLink></p>
    </AccesCompte>
  </section>
</template>

<style scoped>
.compteurs { display: flex; flex-wrap: wrap; gap: 8px 28px; margin: 0 0 14px; }
dt { color: var(--texte-doux); font-size: 0.9rem; }
dd { margin: 0; font-family: var(--police-titres); font-size: 1.3rem; }
fieldset { border: 0; margin: 0 0 14px; padding: 0; min-width: 0; }
legend { padding: 0; margin-bottom: 12px; font-size: 1.2rem; font-weight: 650; line-height: 1.35; }
:focus[tabindex='-1'] { outline: none; }
h2 { margin-top: 0; }
</style>
