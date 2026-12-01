<script setup lang="ts">
import type { Activite, Affectation, PageAffectations, ResultatEquipe, ResultatPresences } from '~/types/campagnes'

// Équipe et présences : confier la même mission à toute une équipe, imprimer la feuille de
// présence d'une activité, puis noter d'un coup qui était là. Une mission confiée ici se voit
// et se modifie ensuite dans « Missions », comme les autres.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Équipe et présences', robots: 'noindex' })
const { appeler, telecharger } = useApiCampagnes()
const { quandPret } = useMoi()
const route = useRoute()
const activites = ref<Activite[]>([])
const choisie = ref('')
const missions = ref<Affectation[]>([])
const suivant = ref<string | null>(null)
const charge = ref(false)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
type Note = { presence: '' | 'present' | 'absent'; heures: number | null }
const notes = reactive<Record<string, Note>>({})
const equipe = reactive({ titre: '', referent: '', equipe: '', zone: '', habilites: false })

const activite = computed(() => activites.value.find(a => a.id === choisie.value) ?? null)
const tenue = computed(() => !!activite.value?.jour && activite.value.jour <= aujourdHui())
const actives = computed(() => missions.value.filter(m => m.statut !== 'annulee'))
const TITRES = { terrain: '', formation: 'Participer à la formation', direct: 'Participer au direct' }

/** Durée prévue d'une mission, en heures arrondies à la demi-heure. */
function duree(m: Affectation): number | null {
  if (!m.heure_debut || !m.heure_fin) return null
  const minutes = (heure: string) => Number(heure.slice(0, 2)) * 60 + Number(heure.slice(3, 5))
  const ecart = minutes(m.heure_fin) - minutes(m.heure_debut)
  return ecart > 0 ? Math.round(ecart / 30) / 2 : null
}

function reprendre(liste: Affectation[]) {
  for (const m of liste) {
    notes[m.id] = { presence: m.presence === 'a_confirmer' ? '' : m.presence, heures: m.heures }
  }
}

async function lister(suite = false) {
  if (!choisie.value) return
  try {
    const page = await appeler<PageAffectations>(`/api/v1/campagnes/${reference.value}/affectations`, {
      query: { activite: choisie.value, limite: 50, ...(suite && suivant.value ? { apres: suivant.value } : {}) },
    })
    missions.value = suite ? [...missions.value, ...page.affectations] : page.affectations
    suivant.value = page.suivant
    reprendre(page.affectations)
    charge.value = true
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function choisir() {
  erreur.value = message.value = ''
  missions.value = []
  suivant.value = null
  charge.value = false
  const a = activite.value
  Object.assign(equipe, { titre: a ? TITRES[a.nature] : '', referent: a?.responsable ?? '', equipe: '', zone: '', habilites: false })
  await lister()
}

async function confier() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const resultat = await appeler<ResultatEquipe>(`/api/v1/campagnes/${reference.value}/affectations/equipe`, {
      method: 'POST', body: { activite_id: choisie.value, ...equipe },
    })
    const deja = resultat.deja ? ` ${resultat.deja} bénévole${resultat.deja > 1 ? 's avaient' : ' avait'} déjà une mission pour cette activité.` : ''
    message.value = resultat.creees
      ? `${resultat.creees} mission${resultat.creees > 1 ? 's confiées' : ' confiée'} : chaque bénévole la voit dans son espace.${deja}`
      : resultat.deja ? `Rien à ajouter.${deja}` : 'Aucune fiche approuvée ne correspond à ces critères.'
    await lister()
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

async function feuille() {
  erreur.value = ''
  try {
    await telecharger(`/api/v1/activites/${choisie.value}/feuille.pdf`, `presences-${reference.value}.pdf`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

function noter(m: Affectation, presence: 'present' | 'absent') {
  const note = notes[m.id]
  if (!note) return
  note.presence = presence
  if (presence === 'absent') note.heures = null
  else if (note.heures === null) note.heures = duree(m)
}

function tousPresents() {
  for (const m of actives.value) if (!notes[m.id]?.presence) noter(m, 'present')
}

const propre = (valeur: number | null) => valeur === null || Number.isNaN(valeur) || (valeur as unknown) === '' ? null : valeur
/** Ce qui a changé depuis le chargement : on n'envoie que cela. */
const changees = computed(() => actives.value.filter((m) => {
  const note = notes[m.id]
  return !!note?.presence && (note.presence !== m.presence || propre(note.heures) !== m.heures)
}))

async function enregistrer() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const resultat = await appeler<ResultatPresences>(`/api/v1/activites/${choisie.value}/presences`, {
      method: 'POST',
      body: {
        presences: changees.value.map(m => ({
          id: m.id, revision_attendue: m.revision, presence: notes[m.id]!.presence,
          heures: notes[m.id]!.presence === 'present' ? propre(notes[m.id]!.heures) : null,
        })),
      },
    })
    message.value = `${resultat.enregistrees} présence${resultat.enregistrees > 1 ? 's enregistrées' : ' enregistrée'}.`
      + (resultat.conflits.length ? ` ${resultat.conflits.length} mission${resultat.conflits.length > 1 ? 's avaient' : ' avait'} changé entre-temps : la liste est rechargée, reprenez-${resultat.conflits.length > 1 ? 'les' : 'la'}.` : '')
    await lister()
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

quandPret(async () => {
  await chargerCampagne()
  try {
    activites.value = await appeler<Activite[]>(`/api/v1/campagnes/${reference.value}/activites`)
    const voulue = String(route.query.activite ?? '')
    if (activites.value.some(a => a.id === voulue)) {
      choisie.value = voulue
      await choisir()
    }
  } catch (e) {
    erreur.value = messageApi(e)
  }
}, COORDINATION)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <h2>Équipe et présences</h2>
      <p class="rappel">Pour une formation ou une séance : confier la même mission à toute une équipe, imprimer la feuille de présence, puis noter d'un coup qui était là.</p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <div class="champ activite">
        <label for="activite">Activité</label>
        <select id="activite" v-model="choisie" @change="choisir">
          <option value="" disabled>Choisir…</option>
          <option v-for="a in activites.filter(x => x.statut !== 'annulee')" :key="a.id" :value="a.id">{{ a.titre }}<template v-if="a.nature !== 'terrain'"> ({{ a.libelle_nature.toLowerCase() }})</template> – {{ jourLong(a.jour) }}</option>
        </select>
        <span v-if="!activites.length" class="aide"><NuxtLink :to="`/campagnes/${reference}/activites`">Ajoutez d'abord une activité</NuxtLink>.</span>
      </div>

      <template v-if="activite">
        <form v-if="campagne?.ouverte" class="carte fiche" @submit.prevent="confier">
          <h3>Confier la mission à une équipe</h3>
          <p class="aide">Chaque bénévole approuvé qui correspond reçoit la mission, au jour et aux heures de l'activité ({{ [jourLong(activite.jour), creneau(activite.heure_debut, activite.heure_fin)].filter(Boolean).join(' ') }}). Qui l'a déjà n'en reçoit pas une seconde.</p>
          <div class="grille-champs">
            <div class="champ"><label for="titre">Ce que font les bénévoles</label><input id="titre" v-model="equipe.titre" required minlength="2" maxlength="200" placeholder="Accueil des participants"></div>
            <div class="champ"><label for="referent">Référent sur place</label><input id="referent" v-model="equipe.referent" required minlength="2" maxlength="120"></div>
            <div class="champ"><label for="equipe">Équipe</label><input id="equipe" v-model="equipe.equipe" maxlength="100" placeholder="Équipe 1"><span class="aide">Telle qu'elle est écrite dans l'annuaire.</span></div>
            <div class="champ"><label for="zone">Zone</label><input id="zone" v-model="equipe.zone" maxlength="100" placeholder="Lafiabougou"></div>
          </div>
          <label class="case">
            <input v-model="equipe.habilites" type="checkbox">
            <span>Seulement les bénévoles dont l'accès nomme cette campagne. Sans équipe ni zone : tous ces bénévoles.</span>
          </label>
          <div class="boutons">
            <button type="submit" class="bouton" :disabled="envoi || !(equipe.equipe || equipe.zone || equipe.habilites)">Confier la mission</button>
          </div>
        </form>

        <div class="entete-page liste">
          <h3>Bénévoles attendus<template v-if="charge"> ({{ actives.length }}{{ suivant ? ' affichés' : '' }})</template></h3>
          <div v-if="actives.length" class="boutons">
            <button type="button" class="bouton bouton-secondaire bouton-petit" @click="feuille">Feuille de présence (PDF)</button>
            <button v-if="tenue && campagne?.ouverte" type="button" class="bouton bouton-discret" @click="tousPresents">Tous présents</button>
          </div>
        </div>
        <p v-if="charge && !actives.length" class="aide">Aucune mission pour cette activité. Confiez-la à une équipe ci-dessus, ou une à une dans « Missions ».</p>
        <p v-else-if="charge && !tenue" class="aide">Les présences se notent le jour de l'activité, ou après. La feuille s'imprime dès maintenant.</p>
        <form v-if="actives.length" @submit.prevent="enregistrer">
          <div class="liste-cartes">
            <article v-for="m in actives" :key="m.id" class="carte ligne presence">
              <div>
                <strong>{{ m.benevole }}</strong>
                <span class="aide"> · {{ m.titre }} · {{ m.reponse === 'acceptee' ? 'a confirmé' : m.reponse === 'refusee' ? 'a décliné' : 'n\'a pas répondu' }}</span>
              </div>
              <fieldset v-if="tenue && campagne?.ouverte && notes[m.id]" class="note">
                <legend class="lecteur-ecran">Présence de {{ m.benevole }}</legend>
                <label><input type="radio" :name="`presence-${m.id}`" :checked="notes[m.id]!.presence === 'present'" @change="noter(m, 'present')"> Présent</label>
                <label><input type="radio" :name="`presence-${m.id}`" :checked="notes[m.id]!.presence === 'absent'" @change="noter(m, 'absent')"> Absent</label>
                <div v-if="notes[m.id]!.presence === 'present'" class="champ heures">
                  <label :for="`heures-${m.id}`">Heures</label>
                  <input :id="`heures-${m.id}`" v-model.number="notes[m.id]!.heures" type="number" inputmode="decimal" min="0" max="24" step="0.5">
                </div>
              </fieldset>
              <span v-else class="aide">{{ m.libelle_presence }}<template v-if="m.heures !== null"> · {{ String(m.heures).replace('.', ',') }} h</template></span>
            </article>
          </div>
          <div v-if="suivant" class="boutons suite"><button type="button" class="bouton bouton-secondaire" @click="lister(true)">Afficher la suite</button></div>
          <div v-if="tenue && campagne?.ouverte" class="boutons enregistrer">
            <button type="submit" class="bouton" :disabled="envoi || !changees.length">Enregistrer {{ changees.length || 'les' }} présence{{ changees.length === 1 ? '' : 's' }}</button>
            <span class="aide">« Présent » passe la mission à « Réalisée ». Les heures sont déclarées par la coordination.</span>
          </div>
        </form>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
h2 { margin: 0 0 4px; }
h3 { margin: 0; font-size: 1.1rem; }
.activite { max-width: 560px; }
.liste { margin-top: 18px; }
.presence { grid-template-columns: 1fr; }
.note { display: flex; flex-wrap: wrap; gap: 6px 18px; align-items: center; margin: 0; }
.note label { display: inline-flex; align-items: center; gap: 8px; font-weight: 600; min-height: 40px; }
.note input[type="radio"] { width: 20px; height: 20px; accent-color: var(--primaire); }
.heures { display: flex; align-items: center; gap: 8px; margin: 0; }
.heures input { width: 6em; }
.suite { justify-content: center; margin-top: 14px; }
.enregistrer { margin-top: 14px; }
.lecteur-ecran { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
