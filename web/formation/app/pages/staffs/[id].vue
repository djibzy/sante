<script setup lang="ts">
import type { MesStaffs, QuestionSaisie, StaffExposant } from '~/types/formation'

// Les staffs de mon groupe : le programme, et ceux que je présente, de la proposition à l'avis reçu.
useSeoMeta({ title: 'Mes staffs', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const vue = ref<MesStaffs | null>(null)
const { erreur, message, envoi, agir, ouvrir } = useActions(async () => {
  vue.value = await appeler<MesStaffs>(`/api/v1/promotions/${id}/staffs`)
})
const edite = ref<StaffExposant | 'nouveau' | null>(null)
const prepare = reactive({ staff: '', support: '', questions: [] as QuestionSaisie[] })
const aVenir = computed(() => vue.value?.programme.filter(s => s.statut === 'retenu') ?? [])
const passes = computed(() => vue.value?.programme.filter(s => s.statut === 'termine').reverse() ?? [])

const QUESTIONS = {
  absentes: 'Pas encore d\'exercice : la séance s\'arrêterait après les questions du groupe.',
  a_relire: 'Votre exercice est chez le professionnel de santé qui le relit.',
  a_corriger: 'Votre exercice est à corriger.',
  relues: 'Votre exercice est validé.',
}
const peutPreparer = (s: StaffExposant) => s.statut === 'retenu' && s.etape === 'attente'

async function propose() {
  const nouveau = edite.value === 'nouveau'
  edite.value = null
  await agir(async () => nouveau ? 'Sujet envoyé. L\'équipe vous répond bientôt.' : 'Sujet corrigé et renvoyé à l\'équipe.')
}
function ouvrirPreparation(s: StaffExposant) {
  Object.assign(prepare, { staff: s.id, support: s.support, questions: s.questions.map(q => ({ ...q, choix: [...q.choix], bonnes: [...q.bonnes] })) })
}
async function preparer() {
  const { questions, probleme } = exerciceStaff(prepare.questions)
  message.value = ''
  erreur.value = probleme
  if (probleme) return
  const reussi = await agir(async () => {
    await appeler(`/api/v1/staffs/${prepare.staff}/preparation`, { method: 'PUT', body: { support: prepare.support, questions } })
    return 'Préparation enregistrée.'
  })
  if (reussi) prepare.staff = ''
}
const confirmer = (s: StaffExposant) => agir(async () => {
  await appeler(`/api/v1/staffs/${s.id}/confirmation`, { method: 'POST' })
  return 'C\'est noté : vous serez là.'
})
const retirer = (s: StaffExposant) => agir(async () => {
  await appeler(`/api/v1/staffs/${s.id}`, { method: 'DELETE' })
  return `« ${s.sujet} » est retiré.`
})
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="ouvrir">
      <div class="entete-page">
        <h1>{{ vue && vue.promotion.genre === 'communaute' ? vue.promotion.titre : 'Staffs' }}</h1>
        <button v-if="vue && !edite" type="button" class="bouton" @click="edite = 'nouveau'; message = ''">Proposer un sujet</button>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <p v-if="!vue && !erreur" class="aide" role="status">Chargement…</p>
      <template v-if="vue">
        <FormulaireStaff v-if="edite" :key="edite === 'nouveau' ? 'nouveau' : edite.id" :promotion="id" :staff="edite === 'nouveau' ? null : edite" @enregistre="propose" @fermer="edite = null" />
        <template v-else>
          <div v-if="vue.lien_telegram" class="carte bloc groupe">
            <p>Les séances se passent dans le groupe Telegram.</p>
            <a :href="vue.lien_telegram" target="_blank" rel="noopener" class="bouton bouton-secondaire">Ouvrir le groupe</a>
            <p v-if="vue.telegram_relie" class="aide">Le bot vous fait entrer si Telegram est relié à <NuxtLink to="/compte">votre compte</NuxtLink>.</p>
          </div>

          <template v-if="vue.les_miens.length">
            <h2>Je présente</h2>
            <article v-for="s in vue.les_miens" :key="s.id" class="carte bloc mien">
              <span class="pastille" :class="{ 'pastille-attente': s.statut !== 'retenu' }">{{ STATUTS_STAFF[s.statut] }}</span>
              <h3>{{ s.sujet }}</h3>
              <p v-if="s.prevu_le" class="aide">{{ formaterDateHeure(s.prevu_le) }}</p>
              <p v-if="s.motif" class="alerte alerte-info">{{ s.motif }}</p>

              <template v-if="s.statut === 'retenu'">
                <details v-if="s.genre === 'expose'">
                  <summary>Le modèle : 5 minutes en tout</summary>
                  <ul>
                    <li><strong>Introduction (1 min)</strong> : présentez-vous, puis donnez vos objectifs.</li>
                    <li><strong>Corps (3 min)</strong> : vos trois points.</li>
                    <li><strong>Conclusion et remerciements (1 min)</strong> : l'essentiel à retenir, puis invitez aux questions.</li>
                  </ul>
                </details>
                <p>{{ QUESTIONS[s.statut_questions] }}<template v-if="s.motif_questions"> {{ s.motif_questions }}</template></p>
                <form v-if="prepare.staff === s.id" @submit.prevent="preparer">
                  <div class="champ">
                    <label :for="`support-${s.id}`">Lien du support (facultatif)</label>
                    <input :id="`support-${s.id}`" v-model="prepare.support" type="url" pattern="https://.+" placeholder="https://…">
                    <span class="aide">Un PDF ou des images, dans Google Drive par exemple. Aucune photo de patient.</span>
                  </div>
                  <QuestionsStaff v-model="prepare.questions" />
                  <div class="boutons">
                    <button type="submit" class="bouton" :disabled="envoi">Enregistrer</button>
                    <button type="button" class="bouton bouton-discret" @click="prepare.staff = ''">Fermer sans enregistrer</button>
                  </div>
                </form>
                <div v-else class="boutons">
                  <button v-if="!s.j_ai_confirme && s.etape !== 'finie'" type="button" class="bouton" :disabled="envoi" @click="confirmer(s)">Je serai là</button>
                  <span v-else-if="s.j_ai_confirme" class="pastille">Présence confirmée</span>
                  <button v-if="peutPreparer(s)" type="button" class="bouton bouton-secondaire" @click="ouvrirPreparation(s)">Préparer mon staff</button>
                </div>
              </template>
              <div v-else-if="s.est_auteur && (s.statut === 'propose' || s.statut === 'a_corriger')" class="boutons">
                <button type="button" class="bouton" :class="{ 'bouton-secondaire': s.statut === 'propose' }" @click="edite = s; message = ''">{{ s.statut === 'a_corriger' ? 'Corriger' : 'Modifier' }}</button>
                <button type="button" class="bouton bouton-discret danger" :disabled="envoi" @click="retirer(s)">Retirer</button>
              </div>
              <div v-if="s.note !== null || s.appreciation" class="alerte alerte-info">
                <strong v-if="s.note !== null">Votre note : {{ surVingt(s.note) }}</strong>
                <p v-if="s.appreciation" class="avis">{{ s.appreciation }}</p>
              </div>
            </article>
          </template>

          <h2>Au programme</h2>
          <ListeStaffs :staffs="aVenir" vide="Aucun staff prévu pour le moment. Proposez un sujet !" />
          <template v-if="passes.length">
            <h2>Déjà passés</h2>
            <ListeStaffs :staffs="passes" vide="" />
          </template>
        </template>
      </template>
      <p><NuxtLink to="/espace">Retour à mon espace</NuxtLink></p>
    </AccesCompte>
  </section>
</template>

<style scoped>
.groupe { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 16px; }
.groupe p { margin: 0; }
.mien h3 { margin: 6px 0 0; }
.mien p { margin: 4px 0 10px; }
.mien details { margin-bottom: 10px; }
.mien summary { cursor: pointer; font-weight: 650; }
.mien > .alerte { margin: 12px 0 0; }
.avis { white-space: pre-line; }
</style>
