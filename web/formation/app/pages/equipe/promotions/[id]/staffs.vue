<script setup lang="ts">
import type { CommunauteEquipe, Orateur, StaffEquipe } from '~/types/formation'

// Les staffs d'un groupe : choisir les sujets, fixer les dates, relire les exercices, suivre la
// séance que le bot conduit, puis noter. La relectrice n'y voit que les exercices.
useSeoMeta({ title: 'Staffs du groupe', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const { estGestionnaire, estRelecteur } = useEquipe()
const staffs = ref<StaffEquipe[]>([])
const relie = ref(true)
const communautes = useCommunautesConnues()
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  const [liste, communaute] = await Promise.all([
    appeler<StaffEquipe[]>(`/api/v1/equipe/promotions/${id}/staffs`),
    estGestionnaire.value ? appeler<CommunauteEquipe>('/api/v1/equipe/communaute') : null,
  ])
  staffs.value = liste
  if (communaute) communautes.value = communaute.promotions.map(p => p.id)
  relie.value = !communaute || communaute.groupes.some(g => g.promotion_id === id)
})

const EN_SEANCE = ['annonce', 'expose', 'questions', 'exercice', 'correction', 'arret']
const enCours = computed(() => staffs.value.filter(s => s.statut === 'retenu' && EN_SEANCE.includes(s.etape)))
const sections = computed(() => [
  { titre: 'À décider', liste: staffs.value.filter(s => s.statut === 'propose') },
  { titre: 'Au programme', liste: staffs.value.filter(s => s.statut === 'retenu' && !EN_SEANCE.includes(s.etape)) },
  { titre: 'Renvoyés à l\'étudiant', liste: staffs.value.filter(s => s.statut === 'a_corriger') },
  { titre: 'Terminés', liste: staffs.value.filter(s => s.statut === 'termine').reverse() },
  { titre: 'Non retenus ou annulés', liste: staffs.value.filter(s => s.statut === 'refuse' || s.statut === 'annule') },
].filter(s => s.liste.length))

// Autour d'une séance, l'écran se met à jour tout seul.
const PROCHE = 20 * 60_000
const aSuivre = () => enCours.value.length || staffs.value.some(s =>
  s.statut === 'retenu' && s.etape === 'attente' && Math.abs(new Date(s.prevu_le!).getTime() - maintenant.value) < PROCHE)
const maintenant = ref(Date.now())
let minuteur: ReturnType<typeof setInterval> | undefined
onMounted(() => {
  let tours = 0
  minuteur = setInterval(async () => {
    maintenant.value = Date.now()
    if (aSuivre() && ++tours % 4 === 0) {
      try {
        staffs.value = await appeler<StaffEquipe[]>(`/api/v1/equipe/promotions/${id}/staffs`)
      } catch { /* réseau absent un instant : l'écran se rattrape au tour suivant */ }
    }
  }, 1000)
})
onUnmounted(() => clearInterval(minuteur))
const reste = (s: StaffEquipe) => Math.max(0, Math.round((new Date(s.fin_etape_le ?? s.prevu_le!).getTime() - maintenant.value) / 1000))
const passe = (s: StaffEquipe) => s.statut === 'retenu' && (s.etape === 'finie' || new Date(s.prevu_le!).getTime() < maintenant.value)

// Un seul petit formulaire ouvert à la fois : « date:<id> », « refus:<id> »…
const ouvert = ref('')
const saisie = reactive({ date: '', motif: '', note: null as number | '' | null, appreciation: '', orateurs: [] as Orateur[] })
function basculer(cle: string, s: StaffEquipe) {
  ouvert.value = cle
  message.value = erreur.value = ''
  Object.assign(saisie, { date: versChamp(s.prevu_le), motif: '', note: s.note, appreciation: s.appreciation, orateurs: s.orateurs.map(o => ({ ...o })) })
}
async function envoyer(s: StaffEquipe, chemin: string, body: object | undefined, suite: string, method: 'POST' | 'PUT' = 'POST') {
  const reussi = await agir(async () => {
    await appeler(`/api/v1/equipe/staffs/${s.id}/${chemin}`, { method, body: body as Record<string, unknown> })
    return suite
  })
  if (reussi) ouvert.value = ''
}
async function valider(s: StaffEquipe) {
  const action = ouvert.value.split(':')[0]
  const prevu_le = depuisChamp(saisie.date)
  const { motif } = saisie
  if (action === 'retenir') await envoyer(s, 'decision', { statut: 'retenu', prevu_le }, 'Sujet retenu. L\'étudiant est prévenu, avec le modèle à suivre.')
  if (action === 'corriger') await envoyer(s, 'decision', { statut: 'a_corriger', motif }, 'L\'étudiant est prévenu.')
  if (action === 'refuser') await envoyer(s, 'decision', { statut: 'refuse', motif }, 'L\'étudiant est prévenu.')
  if (action === 'reporter') await envoyer(s, 'date', { prevu_le }, 'Nouvelle date enregistrée. L\'étudiant devra confirmer de nouveau.', 'PUT')
  if (action === 'annuler') await envoyer(s, 'annulation', { motif }, 'Staff annulé. L\'étudiant est prévenu.')
  if (action === 'renvoyer') await envoyer(s, 'relecture', { valide: false, motif }, 'L\'étudiant est prévenu de ce qu\'il faut corriger.')
  if (action === 'noter') {
    const reussi = await agir(async () => {
      await appeler(`/api/v1/equipe/exposes/${s.expose_id}/note`, { method: 'POST', body: corpsNote(saisie) })
      return 'Note enregistrée. Seuls ceux qui ont présenté la voient.'
    })
    if (reussi) ouvert.value = ''
  }
}
const LIBELLES: Record<string, string> = {
  retenir: 'Retenir à cette date', corriger: 'Demander la correction', refuser: 'Ne pas retenir', reporter: 'Changer la date',
  annuler: 'Annuler le staff', renvoyer: 'Renvoyer à l\'étudiant', noter: 'Enregistrer la note',
}
const QUESTIONS = { absentes: 'Pas encore d\'exercice', a_relire: 'Exercice à relire', a_corriger: 'Exercice à corriger par l\'étudiant', relues: 'Exercice validé' }
const confirme = (s: StaffEquipe) => s.exposants.some(e => e.a_confirme)
</script>

<template>
  <section class="conteneur">
    <AccesCompte equipe @pret="ouvrir">
      <OngletsPromotion :id="id" />
      <h1>Staffs</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>
      <p v-if="charge && !relie" class="alerte alerte-info">Aucun groupe Telegram n'est relié : le bot ne peut pas conduire les séances. <NuxtLink to="/equipe/communaute">Relier un groupe</NuxtLink></p>
      <p v-if="charge && !staffs.length">Aucun sujet proposé pour le moment. Les étudiants acceptés en proposent depuis leur espace.</p>

      <article v-for="s in enCours" :key="s.id" class="carte bloc direct">
        <span class="pastille pastille-accent">{{ s.etape === 'annonce' ? 'Bientôt' : 'En direct' }}</span>
        <h2>{{ s.sujet }}</h2>
        <p>{{ s.exposants.map(e => e.nom).join(', ') }}</p>
        <p class="etape"><strong>{{ ETAPES_STAFF[s.etape] }}<template v-if="s.rang"> · question {{ s.rang }} sur {{ s.questions.length }}</template></strong><span class="chiffre" role="timer">{{ formaterCompte(reste(s)) }}</span></p>
        <p>{{ compter(s.presents, 'présent') }}</p>
        <p v-if="s.etape === 'annonce' && !confirme(s)" class="alerte alerte-info">L'exposant n'a pas confirmé : la séance ne commencera pas toute seule.</p>
        <div v-if="estGestionnaire" class="boutons">
          <button type="button" class="bouton" :disabled="envoi || s.etape === 'arret'" @click="envoyer(s, 'conduite', { geste: 'suivant' }, 'Le bot passe à la suite dans quelques secondes.')">{{ s.etape === 'annonce' ? 'Commencer maintenant' : 'Passer à la suite' }}</button>
          <template v-if="s.etape !== 'annonce'">
            <button type="button" class="bouton bouton-secondaire" :disabled="envoi || s.etape === 'arret'" @click="envoyer(s, 'conduite', { geste: 'prolonger' }, 'Deux minutes de plus.')">2 minutes de plus</button>
            <button type="button" class="bouton bouton-discret danger" :disabled="envoi || s.etape === 'arret'" @click="envoyer(s, 'conduite', { geste: 'arreter' }, 'Le bot termine la séance et rouvre le groupe.')">Arrêter la séance</button>
          </template>
        </div>
      </article>

      <section v-for="groupe in sections" :key="groupe.titre">
        <h2>{{ groupe.titre }}</h2>
        <article v-for="s in groupe.liste" :key="s.id" class="carte bloc staff">
          <header>
            <div>
              <span class="aide">{{ s.genre === 'exercice' ? 'Exercice proposé' : 'Exposé' }}<template v-if="s.prevu_le"> · {{ formaterDateHeure(s.prevu_le) }}</template></span>
              <h3>{{ s.sujet }}</h3>
            </div>
            <span v-if="s.statut === 'retenu' && passe(s)" class="pastille pastille-attente">N'a pas eu lieu</span>
            <span v-else-if="s.statut === 'retenu' && estGestionnaire" class="pastille" :class="{ 'pastille-attente': !confirme(s) }">{{ confirme(s) ? 'Présence confirmée' : 'Pas encore confirmé' }}</span>
          </header>
          <p v-if="s.exposants.length">{{ s.exposants.map(e => `${e.nom} (${e.ecole}, ${e.filiere})`).join(', ') }}</p>
          <ol v-if="s.plan.length" class="plan"><li v-for="p in s.plan" :key="p">{{ p }}</li></ol>
          <p v-if="s.motivation">« {{ s.motivation }} »</p>
          <p v-if="s.statut === 'propose' && s.disponibilites" class="aide">Possible : {{ s.disponibilites }}</p>
          <p v-if="s.motif" class="aide">Votre réponse : {{ s.motif }}</p>
          <p v-if="s.statut === 'termine'">{{ compter(s.presents, 'présent') }}<template v-if="s.note !== null"> · note de l'exposé : {{ surVingt(s.note) }}</template></p>
          <p v-if="s.appreciation" class="aide">{{ s.appreciation }}</p>

          <details v-if="s.questions.length" :open="estRelecteur && s.statut_questions === 'a_relire'">
            <summary>{{ QUESTIONS[s.statut_questions] }}<template v-if="s.relue_par"> par {{ s.relue_par }}</template></summary>
            <ol class="questions"><li v-for="q in s.questions" :key="q.enonce"><LectureQuestion :question="q" /></li></ol>
          </details>
          <p v-else-if="s.statut === 'retenu'" class="aide">Pas encore d'exercice : sans questions relues, la séance se fera sans exercice.</p>
          <details v-if="s.resultats.length">
            <summary>Résultats de l'exercice ({{ s.resultats.length }})</summary>
            <ul><li v-for="r in s.resultats" :key="r.nom + r.pseudonyme">{{ r.nom }} ({{ r.pseudonyme }}) : {{ r.bonnes }} sur {{ s.questions.length }}</li></ul>
          </details>
          <a v-if="s.support" :href="s.support" target="_blank" rel="noopener">Ouvrir le support</a>

          <form v-if="ouvert.endsWith(s.id)" class="reponse" @submit.prevent="valider(s)">
            <div v-if="/^(retenir|reporter)/.test(ouvert)" class="champ"><label :for="`date-${s.id}`">Date et heure (Bamako)</label><input :id="`date-${s.id}`" v-model="saisie.date" type="datetime-local" required></div>
            <div v-else-if="ouvert.startsWith('noter')" class="grille-champs">
              <div class="champ"><label :for="`note-${s.id}`">Note sur 20</label><input :id="`note-${s.id}`" v-model.number="saisie.note" type="number" min="0" max="20" step="1"></div>
              <div class="champ"><label :for="`avis-${s.id}`">Appréciation</label><textarea :id="`avis-${s.id}`" v-model="saisie.appreciation" rows="2" maxlength="1000" /></div>
            </div>
            <div v-else class="champ"><label :for="`motif-${s.id}`">Que faut-il dire à l'étudiant ?</label><textarea :id="`motif-${s.id}`" v-model="saisie.motif" rows="2" required minlength="3" maxlength="500" /></div>
            <NotesOrateurs v-if="ouvert.startsWith('noter')" v-model="saisie.orateurs" :uid="s.id" />
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">{{ LIBELLES[ouvert.split(':')[0]!] }}</button>
              <button type="button" class="bouton bouton-discret" @click="ouvert = ''">Fermer</button>
            </div>
          </form>
          <div v-else class="boutons">
            <template v-if="estRelecteur && s.statut_questions === 'a_relire' && s.statut !== 'termine'">
              <button type="button" class="bouton" :disabled="envoi" @click="envoyer(s, 'relecture', { valide: true }, 'Exercice validé. Il sera posé pendant la séance.')">Valider l'exercice</button>
              <button type="button" class="bouton bouton-secondaire" @click="basculer(`renvoyer:${s.id}`, s)">À corriger</button>
            </template>
            <template v-if="estGestionnaire && s.statut === 'propose'">
              <button type="button" class="bouton" @click="basculer(`retenir:${s.id}`, s)">Retenir</button>
              <button type="button" class="bouton bouton-secondaire" @click="basculer(`corriger:${s.id}`, s)">Demander une correction</button>
              <button type="button" class="bouton bouton-discret danger" @click="basculer(`refuser:${s.id}`, s)">Refuser</button>
            </template>
            <template v-if="estGestionnaire && s.statut === 'retenu'">
              <button v-if="!confirme(s) && !passe(s)" type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="envoyer(s, 'confirmation', undefined, 'Présence confirmée.')">Il m'a dit oui</button>
              <button type="button" class="bouton" :class="{ 'bouton-secondaire': !passe(s) }" @click="basculer(`reporter:${s.id}`, s)">Changer la date</button>
              <button type="button" class="bouton bouton-discret danger" @click="basculer(`annuler:${s.id}`, s)">Annuler</button>
            </template>
            <button v-if="estGestionnaire && s.statut === 'termine' && s.expose_id" type="button" class="bouton" :class="{ 'bouton-secondaire': s.note !== null }" @click="basculer(`noter:${s.id}`, s)">{{ s.note === null ? 'Noter l\'exposé' : 'Changer la note' }}</button>
          </div>
        </article>
      </section>
    </AccesCompte>
  </section>
</template>

<style scoped>
.direct { border: 2px solid var(--primaire); }
.direct h2 { margin: 8px 0 0; }
.direct p { margin: 4px 0 10px; }
.etape { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 4px 16px; }
.etape .chiffre { font-size: 1.8rem; font-variant-numeric: tabular-nums; }
.staff header { display: flex; flex-wrap: wrap; gap: 8px; justify-content: space-between; align-items: start; }
.staff h3 { margin: 0; }
.staff p { margin: 4px 0 10px; }
.plan { margin: 0 0 10px; padding-left: 1.3em; }
details { margin-bottom: 10px; }
summary { cursor: pointer; font-weight: 650; }
.questions { display: grid; gap: 14px; padding-left: 1.4em; }
.staff > .boutons, .reponse { margin-top: 12px; }
</style>
