<script setup lang="ts">
import type { DiscussionGroupe, Groupe, MesGroupes, MessageGroupe } from '~/types/professionnels'

// Les discussions d'un groupe anonyme, pour un membre ou pour un modérateur (`equipe`).
const props = defineProps<{ groupe: Groupe, etat?: MesGroupes, equipe?: boolean }>()
const racine = props.equipe ? '/api/v1/equipe/groupes' : '/api/v1/groupes'
const PAR_PAGE = 30
const { appeler } = useApiProfessionnels()
const { relire } = useAttente()
const discussions = ref<DiscussionGroupe[]>([])
const suite = ref(false)
const cherche = ref('')
const miennes = ref(false)
const nouveau = reactive({ sujet: '', texte: '', montrer_metier: false, sans_patient: false })
const reponse = reactive({ a: '', texte: '', montrer_metier: false, sans_patient: false })
const aExclure = ref('')
const ferme = computed(() => props.groupe.statut !== 'ouvert' || !!props.etat?.exclu)
const lire = (avant?: string) => appeler<DiscussionGroupe[]>(`${racine}/${props.groupe.id}/discussions`, {
  query: { ...(cherche.value.trim() && { q: cherche.value.trim() }), ...(miennes.value && { miennes: true }), ...(avant && { avant }) },
})
const { erreur, message: annonce, envoi, charge, agir, ouvrir } = useActions(async () => {
  discussions.value = await lire()
  suite.value = discussions.value.length === PAR_PAGE
  if (props.equipe) void relire()
})
onMounted(ouvrir)

const poster = (corps: Record<string, unknown>) => appeler(`${racine}/${props.groupe.id}/messages`, { method: 'POST', body: corps })
async function ecrire() {
  const reussi = await agir(async () => {
    await poster({ ...nouveau })
    cherche.value = ''
  })
  if (reussi) Object.assign(nouveau, { sujet: '', texte: '', montrer_metier: false, sans_patient: false })
}
function preparer(d: DiscussionGroupe) {
  Object.assign(reponse, { a: d.id, texte: '', montrer_metier: false, sans_patient: false })
  void nextTick(() => document.getElementById(`reponse-${d.id}`)?.focus())
}
async function repondre() {
  const { a, ...corps } = reponse
  if (await agir(async () => { await poster({ ...corps, reponse_a: a }) })) reponse.a = ''
}
async function plus() {
  try {
    const recues = await lire(discussions.value.at(-1)!.dernier_id)
    discussions.value.push(...recues)
    suite.value = recues.length === PAR_PAGE
  } catch (e) {
    erreur.value = messageErreur(e)
  }
}
const retirer = (m: MessageGroupe) => agir(async () => {
  await appeler(`${racine}/messages/${m.id}`, { method: 'DELETE' })
  return 'Message retiré.'
})
const signaler = (m: MessageGroupe, motif: string) => agir(async () => {
  await appeler(`${racine}/messages/${m.id}/signalement`, { method: 'POST', body: { motif } })
  return 'Merci. Les modérateurs sont prévenus, sans savoir qui signale.'
})
async function exclure(corps: { jours: number | null, motif: string }) {
  const reussi = await agir(async () => {
    await appeler(`${racine}/messages/${aExclure.value}/exclusion`, { method: 'POST', body: corps })
    return 'Message retiré et auteur exclu.'
  })
  if (reussi) aExclure.value = ''
}
</script>

<template>
  <div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div v-if="annonce" class="alerte alerte-succes" role="status">{{ annonce }}</div>
    <template v-if="charge">
      <form v-if="!ferme" class="carte bloc" @submit.prevent="ecrire">
        <div class="champ"><label for="sujet">{{ equipe ? 'Sujet, au nom de l\'équipe' : 'Votre question en quelques mots' }}</label><input id="sujet" v-model="nouveau.sujet" required maxlength="120"></div>
        <div class="champ">
          <label for="texte">Votre message</label>
          <textarea id="texte" v-model="nouveau.texte" rows="4" maxlength="2000" required />
          <span class="aide">Posez une question générale. Jamais l'histoire d'un patient, même sans son nom. Ni votre service, ni votre centre.</span>
        </div>
        <template v-if="!equipe">
          <label v-if="etat?.metier_montrable" class="case"><input v-model="nouveau.montrer_metier" type="checkbox"> <span>Montrer mon métier (facultatif)</span></label>
          <label class="case"><input v-model="nouveau.sans_patient" type="checkbox" required> <span>Mon message ne parle d'aucun patient et ne permet de reconnaître personne</span></label>
        </template>
        <button type="submit" class="bouton" :disabled="envoi || !nouveau.texte.trim()">{{ equipe ? 'Publier au nom de l\'équipe' : 'Publier sans mon nom' }}</button>
      </form>
      <form class="grille-champs filtres" role="search" @submit.prevent="ouvrir">
        <div class="champ"><label for="cherche">Chercher</label><input id="cherche" v-model="cherche" type="search" maxlength="80" @search="ouvrir"></div>
        <button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Actualiser</button>
      </form>
      <label v-if="!equipe" class="case"><input v-model="miennes" type="checkbox" @change="ouvrir"> <span>Seulement les discussions où j'ai écrit</span></label>
      <p v-if="!discussions.length" role="status">{{ miennes || cherche ? 'Aucune discussion avec ces choix.' : 'Aucune discussion pour le moment.' }}</p>
      <ol class="liste-simple fil">
        <li v-for="d in discussions" :key="d.id" class="carte" :class="{ equipe: d.equipe }">
          <h2 v-if="d.sujet">{{ d.sujet }}</h2>
          <MessageDeGroupe :message="d" :equipe="equipe" :envoi="envoi" :ferme="ferme" @repondre="preparer(d)" @retirer="retirer(d)" @signaler="signaler(d, $event)" @exclure="aExclure = d.id" />
          <ExclureAuteur v-if="aExclure === d.id" :message-id="d.id" :envoi="envoi" @exclure="exclure" @annuler="aExclure = ''" />
          <ol v-if="d.reponses.length" class="reponses" aria-label="Réponses">
            <li v-for="r in d.reponses" :key="r.id">
              <MessageDeGroupe :message="r" :equipe="equipe" :envoi="envoi" :ferme="ferme" @repondre="preparer(d)" @retirer="retirer(r)" @signaler="signaler(r, $event)" @exclure="aExclure = r.id" />
              <ExclureAuteur v-if="aExclure === r.id" :message-id="r.id" :envoi="envoi" @exclure="exclure" @annuler="aExclure = ''" />
            </li>
          </ol>
          <form v-if="reponse.a === d.id && !ferme" class="repondre" @submit.prevent="repondre">
            <div class="champ"><label :for="`reponse-${d.id}`">Votre réponse</label><textarea :id="`reponse-${d.id}`" v-model="reponse.texte" rows="3" maxlength="2000" required /></div>
            <template v-if="!equipe">
              <label v-if="etat?.metier_montrable" class="case"><input v-model="reponse.montrer_metier" type="checkbox"> <span>Montrer mon métier (facultatif)</span></label>
              <label class="case"><input v-model="reponse.sans_patient" type="checkbox" required> <span>Ma réponse ne parle d'aucun patient et ne permet de reconnaître personne</span></label>
            </template>
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi || !reponse.texte.trim()">Envoyer la réponse</button>
              <button type="button" class="bouton bouton-discret" @click="reponse.a = ''">Annuler</button>
            </div>
          </form>
        </li>
      </ol>
      <p v-if="suite"><button type="button" class="bouton bouton-secondaire" @click="plus">Discussions plus anciennes</button></p>
    </template>
    <p v-else-if="!erreur" class="aide" role="status">Chargement…</p>
  </div>
</template>

<style scoped>
.filtres { align-items: end; margin: 0 0 4px; }
.filtres .bouton { margin-bottom: 1rem; }
.fil > li { padding: 14px 18px; }
.fil > li.equipe { border-left: 5px solid var(--primaire); }
.fil h2 { margin: 0 0 6px; font-size: 1.15rem; overflow-wrap: anywhere; }
.reponses { list-style: none; margin: 10px 0 0; padding: 0 0 0 14px; border-left: 2px solid var(--bordure); display: grid; gap: 10px; }
.repondre { margin-top: 12px; }
.fil + p { margin-top: 16px; }
</style>
