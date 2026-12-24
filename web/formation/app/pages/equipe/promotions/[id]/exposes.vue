<script setup lang="ts">
import type { Expose, InscriptionEquipe, Orateur } from '~/types/formation'

// Planifier les exposés de la promotion, choisir qui présente, puis noter après la séance.
useSeoMeta({ title: 'Exposés de la promotion', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const chemin = `/api/v1/equipe/promotions/${id}`
const exposes = ref<Expose[]>([])
const etudiants = ref<InscriptionEquipe[]>([])
const { erreur, message, envoi, charge, agir, ouvrir } = useActions(async () => {
  const [recus, inscriptions] = await Promise.all([
    appeler<Expose[]>(`${chemin}/exposes`), appeler<InscriptionEquipe[]>(`${chemin}/inscriptions`),
  ])
  exposes.value = recus
  etudiants.value = inscriptions.filter(i => i.statut === 'acceptee')
})

const VIDE = { titre: '', consigne: '', lieu: '', prevu_le: '', support: '' }
const fiche = reactive({ ...VIDE, orateurs: [] as string[] })
const edite = ref<Expose | 'nouveau' | null>(null)
const note = reactive({ expose: '', note: null as number | '' | null, appreciation: '', orateurs: [] as Orateur[] })
const aSupprimer = ref('')
const passe = (e: Expose) => new Date(e.prevu_le).getTime() <= Date.now()

function modifier(e: Expose | null) {
  edite.value = e ?? 'nouveau'
  message.value = erreur.value = ''
  Object.assign(fiche, e
    ? { titre: e.titre, consigne: e.consigne, lieu: e.lieu, support: e.support, prevu_le: versChamp(e.prevu_le), orateurs: e.orateurs.map(o => o.inscription_id) }
    : { ...VIDE, orateurs: [] })
}
async function enregistrer() {
  const e = edite.value
  const body = { ...fiche, prevu_le: depuisChamp(fiche.prevu_le) }
  const reussi = await agir(async () => {
    if (e && e !== 'nouveau') await appeler(`/api/v1/equipe/exposes/${e.id}`, { method: 'PUT', body })
    else await appeler(`${chemin}/exposes`, { method: 'POST', body })
    return 'Exposé enregistré. Les étudiants le voient dans leur espace, et la veille un rappel part par Telegram.'
  })
  if (reussi) edite.value = null
}
function ouvrirNote(e: Expose) {
  Object.assign(note, { expose: e.id, note: e.note, appreciation: e.appreciation, orateurs: e.orateurs.map(o => ({ ...o })) })
}
async function noter() {
  const body = corpsNote(note)
  const reussi = await agir(async () => {
    await appeler(`/api/v1/equipe/exposes/${note.expose}/note`, { method: 'POST', body })
    return 'Note enregistrée. Seuls les étudiants qui ont présenté la voient.'
  })
  if (reussi) note.expose = ''
}
async function supprimer(e: Expose) {
  await agir(async () => {
    await appeler(`/api/v1/equipe/exposes/${e.id}`, { method: 'DELETE' })
    return `« ${e.titre} » est annulé.`
  })
  aSupprimer.value = ''
}
</script>

<template>
  <section class="conteneur">
    <AccesCompte equipe @pret="ouvrir">
      <OngletsPromotion :id="id" />
      <div class="entete-page">
        <h1>Exposés</h1>
        <button v-if="!edite" type="button" class="bouton" :disabled="!charge" @click="modifier(null)">Planifier un exposé</button>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <form v-if="edite" class="carte bloc" @submit.prevent="enregistrer">
        <h2>{{ edite === 'nouveau' ? 'Nouvel exposé' : 'Modifier l\'exposé' }}</h2>
        <div class="grille-champs">
          <div class="champ"><label for="titre">Sujet</label><input id="titre" v-model="fiche.titre" required minlength="3" maxlength="160"></div>
          <div class="champ"><label for="prevu">Date et heure (Bamako)</label><input id="prevu" v-model="fiche.prevu_le" type="datetime-local" required></div>
          <div class="champ"><label for="lieu">Lieu (facultatif)</label><input id="lieu" v-model="fiche.lieu" maxlength="160" placeholder="Salle 3, ou en ligne"></div>
        </div>
        <div class="champ"><label for="consigne">Consigne (facultatif)</label><textarea id="consigne" v-model="fiche.consigne" rows="3" maxlength="1000" /></div>
        <div class="champ"><label for="support">Lien du support (facultatif)</label><input id="support" v-model="fiche.support" type="url" pattern="https://.+" placeholder="https://…"></div>
        <fieldset>
          <legend>Qui présente ?</legend>
          <p v-if="!etudiants.length" class="aide">Aucun étudiant accepté pour le moment. Vous pourrez les ajouter ensuite.</p>
          <label v-for="i in etudiants" :key="i.id" class="case"><input v-model="fiche.orateurs" type="checkbox" :value="i.id"> <span>{{ i.nom }} <span class="aide">({{ i.pseudonyme }})</span></span></label>
        </fieldset>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Enregistrer l'exposé</button>
          <button type="button" class="bouton bouton-discret" @click="edite = null">Fermer sans enregistrer</button>
        </div>
      </form>

      <template v-else>
        <p v-if="charge && !exposes.length">Aucun exposé pour le moment.</p>
        <article v-for="e in exposes" :key="e.id" class="carte bloc expose">
          <h2>{{ e.titre }}</h2>
          <p class="aide">{{ formaterDateHeure(e.prevu_le) }}<template v-if="e.lieu"> · {{ e.lieu }}</template></p>
          <p>{{ e.orateurs.length ? `Présenté par ${e.orateurs.map(o => o.nom).join(', ')}` : 'Personne n\'est encore choisi.' }}</p>
          <p v-if="e.note !== null || e.appreciation"><strong v-if="e.note !== null">{{ surVingt(e.note) }}</strong> {{ e.appreciation }}</p>
          <p v-for="o in e.orateurs.filter(x => x.note !== null || x.appreciation)" :key="o.inscription_id" class="aide">{{ o.nom }} : {{ [o.note === null ? '' : surVingt(o.note), o.appreciation].filter(Boolean).join(' · ') }}</p>
          <form v-if="note.expose === e.id" @submit.prevent="noter">
            <div class="grille-champs">
              <div class="champ"><label :for="`note-${e.id}`">Note sur 20</label><input :id="`note-${e.id}`" v-model.number="note.note" type="number" min="0" max="20" step="1"></div>
              <div class="champ"><label :for="`avis-${e.id}`">Appréciation</label><textarea :id="`avis-${e.id}`" v-model="note.appreciation" rows="2" maxlength="1000" /></div>
            </div>
            <NotesOrateurs v-model="note.orateurs" :uid="e.id" />
            <div class="boutons">
              <button type="submit" class="bouton" :disabled="envoi">Enregistrer la note</button>
              <button type="button" class="bouton bouton-discret" @click="note.expose = ''">Annuler</button>
            </div>
          </form>
          <div v-else-if="aSupprimer === e.id" role="alert">
            <p>L'exposé disparaîtra du programme des étudiants. L'annuler ?</p>
            <div class="boutons">
              <button type="button" class="bouton" :disabled="envoi" @click="supprimer(e)">Oui, annuler l'exposé</button>
              <button type="button" class="bouton bouton-discret" @click="aSupprimer = ''">Le garder</button>
            </div>
          </div>
          <div v-else class="boutons">
            <button v-if="passe(e)" type="button" class="bouton" @click="ouvrirNote(e)">{{ e.note === null ? 'Noter' : 'Changer la note' }}</button>
            <button type="button" class="bouton bouton-secondaire" @click="modifier(e)">Modifier</button>
            <button v-if="e.note === null" type="button" class="bouton bouton-discret danger" @click="aSupprimer = e.id">Annuler l'exposé</button>
          </div>
        </article>
      </template>
    </AccesCompte>
  </section>
</template>

<style scoped>
.expose h2 { margin: 0; }
.expose p { margin: 4px 0 10px; }
fieldset { min-width: 0; margin: 0 0 16px; padding: 0; border: 0; }
legend { font-weight: 650; margin-bottom: 8px; }
.case { margin: 0 0 10px; }
</style>
