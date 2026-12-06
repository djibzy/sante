<script setup lang="ts">
import type { Activite, Affectation, PageAffectations, PageProfils, Profil } from '~/types/campagnes'

// Missions : qui fait quoi, où et quand. Une mission de terrain est liée à une activité et n'a
// aucun texte libre. Le bénévole confirme depuis son espace ; changer le jour, l'heure ou
// l'activité lui redemande sa confirmation.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Missions', robots: 'noindex' })
const { appeler, telecharger } = useApiCampagnes()
const { quandPret } = useMoi()
const missions = ref<Affectation[]>([])
const suivant = ref<string | null>(null)
const charge = ref(false)
const activites = ref<Activite[]>([])
const benevoles = ref<Profil[]>([])
const recherche = ref('')
const filtre = reactive({ q: '', jour: '', statut: '', genre: '' })
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const edite = ref<string | null>(null) // id, « nouvelle » ou rien
const annule = ref<string | null>(null)

const STATUTS = [
  { cle: 'proposee', libelle: 'Proposée' }, { cle: 'acceptee', libelle: 'Acceptée' },
  { cle: 'briefee', libelle: 'Briefée' }, { cle: 'realisee', libelle: 'Réalisée' },
]
const VIDE = {
  profil_id: '', activite_id: '', titre: '', jour: '', heure_debut: '', heure_fin: '', referent: '',
  statut: 'proposee', presence: 'a_confirmer', heures: null as number | null,
}
const fiche = reactive({ ...VIDE })
const courante = computed(() => missions.value.find(m => m.id === edite.value) ?? null)
const utilisables = computed(() => activites.value.filter(a => a.statut !== 'annulee' || a.id === fiche.activite_id))

async function lister(suite = false) {
  try {
    const page = await appeler<PageAffectations>(`/api/v1/campagnes/${reference.value}/affectations`, {
      query: {
        ...Object.fromEntries(Object.entries(filtre).filter(([, v]) => v)),
        ...(suite && suivant.value ? { apres: suivant.value } : {}),
      },
    })
    missions.value = suite ? [...missions.value, ...page.affectations] : page.affectations
    suivant.value = page.suivant
    charge.value = true
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function chercherBenevoles() {
  try {
    const page = await appeler<PageProfils>('/api/v1/profils', {
      query: { statut: 'approuvee', limite: 50, ...(recherche.value.trim() ? { q: recherche.value.trim() } : {}) },
    })
    benevoles.value = page.profils
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

function reprendreActivite() {
  const a = activites.value.find(x => x.id === fiche.activite_id)
  if (!a || edite.value !== 'nouvelle') return
  Object.assign(fiche, {
    jour: a.jour ?? '', heure_debut: pourChampHeure(a.heure_debut), heure_fin: pourChampHeure(a.heure_fin),
    referent: fiche.referent || a.responsable,
  })
}

async function editer(m: Affectation | null) {
  erreur.value = message.value = ''
  annule.value = null
  edite.value = m?.id ?? 'nouvelle'
  Object.assign(fiche, m
    ? {
        profil_id: m.profil_id, activite_id: m.activite_id ?? '', titre: m.titre, jour: m.jour ?? '',
        heure_debut: pourChampHeure(m.heure_debut), heure_fin: pourChampHeure(m.heure_fin),
        referent: m.referent, statut: m.statut, presence: m.presence, heures: m.heures,
      }
    : VIDE)
  if (!m && !benevoles.value.length) await chercherBenevoles()
}

async function enregistrer() {
  const corps = {
    ...fiche,
    jour: fiche.jour || null, heure_debut: fiche.heure_debut || null, heure_fin: fiche.heure_fin || null,
    heures: fiche.heures === null || Number.isNaN(fiche.heures) || (fiche.heures as unknown) === '' ? null : fiche.heures,
    ...(courante.value ? { revision_attendue: courante.value.revision } : {}),
  }
  erreur.value = message.value = ''
  envoi.value = true
  try {
    if (courante.value) {
      await appeler(`/api/v1/affectations/${courante.value.id}`, { method: 'PATCH', body: corps })
    } else {
      await appeler(`/api/v1/campagnes/${reference.value}/affectations`, { method: 'POST', body: corps })
    }
    message.value = courante.value ? 'Mission corrigée.' : 'Mission confiée : le bénévole la voit dans son espace.'
    edite.value = null
    await lister()
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) {
      edite.value = null
      await lister()
    }
  } finally {
    envoi.value = false
  }
}

async function annuler(m: Affectation) {
  if (annule.value !== m.id) {
    annule.value = m.id
    return
  }
  erreur.value = message.value = ''
  try {
    await appeler(`/api/v1/affectations/${m.id}/annulation`, { method: 'POST', body: { revision_attendue: m.revision } })
    message.value = 'Mission annulée.'
  } catch (e) {
    erreur.value = messageApi(e)
  }
  annule.value = null
  await lister()
}

/** Toutes les attestations de la campagne, une page par bénévole : à imprimer, signer, tamponner. */
const enLot = ref(false)
async function attestationsEnLot() {
  erreur.value = message.value = ''
  enLot.value = true
  try {
    await telecharger(`/api/v1/campagnes/${reference.value}/attestations`, `attestations-${reference.value}.pdf`)
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    enLot.value = false
  }
}

/** L'attestation du bénévole, remise par la coordination (pour qui n'a pas de compte). */
async function attestation(m: Affectation) {
  erreur.value = message.value = ''
  try {
    await telecharger(`/api/v1/campagnes/${reference.value}/attestations/${m.profil_id}`, `attestation-${reference.value}.pdf`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

const reponse = (m: Affectation) => m.reponse === 'acceptee' ? 'a confirmé' : m.reponse === 'refusee' ? 'a décliné' : 'n\'a pas encore répondu'

quandPret(async () => {
  await Promise.all([chargerCampagne(), lister()])
  try {
    activites.value = await appeler<Activite[]>(`/api/v1/campagnes/${reference.value}/activites`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}, COORDINATION)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <div class="entete-page">
        <h2>Missions</h2>
        <div class="boutons">
          <NuxtLink class="bouton bouton-secondaire" :to="`/campagnes/${reference}/presences`">Équipe et présences</NuxtLink>
          <button type="button" class="bouton bouton-secondaire" :disabled="enLot" @click="attestationsEnLot">{{ enLot ? 'Préparation…' : 'Toutes les attestations (PDF)' }}</button>
          <button v-if="campagne?.ouverte && edite !== 'nouvelle'" type="button" class="bouton" @click="editer(null)">Confier une mission</button>
        </div>
      </div>
      <AnnonceTelegram v-if="campagne?.ouverte" :reference="reference" />
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <form v-if="edite" class="carte fiche" @submit.prevent="enregistrer">
        <h3>{{ courante ? `Mission de ${courante.benevole ?? 'ce bénévole'}` : 'Nouvelle mission' }}</h3>
        <p v-if="!activites.length" class="alerte alerte-info" role="note">
          Une mission se rattache à une activité (séance, formation, direct).
          <NuxtLink :to="`/campagnes/${reference}/activites`">Ajoutez d'abord une activité</NuxtLink>.
        </p>
        <div class="grille-champs">
          <template v-if="!courante">
            <div class="champ">
              <label for="recherche">Chercher un bénévole</label>
              <input id="recherche" v-model="recherche" type="search" maxlength="80" placeholder="Nom, zone, équipe" @change="chercherBenevoles" @keydown.enter.prevent="chercherBenevoles">
              <span class="aide">Seules les fiches approuvées sont proposées.</span>
            </div>
            <div class="champ">
              <label for="benevole">Bénévole</label>
              <select id="benevole" v-model="fiche.profil_id" required>
                <option value="" disabled>Choisir…</option>
                <option v-for="b in benevoles" :key="b.id" :value="b.id">{{ b.prenom }} {{ b.nom }}<template v-if="b.zone"> – {{ b.zone }}</template></option>
              </select>
              <span v-if="!benevoles.length" class="aide">Aucune fiche approuvée. <NuxtLink to="/annuaire">Voir l'annuaire</NuxtLink></span>
            </div>
          </template>
          <div class="champ">
            <label for="activite">Activité</label>
            <select id="activite" v-model="fiche.activite_id" required @change="reprendreActivite">
              <option value="" disabled>Choisir…</option>
              <option v-for="a in utilisables" :key="a.id" :value="a.id">{{ a.titre }}<template v-if="a.nature !== 'terrain'"> ({{ a.libelle_nature.toLowerCase() }})</template><template v-if="a.jour"> – {{ jourLong(a.jour) }}</template></option>
            </select>
          </div>
          <div class="champ"><label for="titre">Ce que fait le bénévole</label><input id="titre" v-model="fiche.titre" required minlength="2" maxlength="200" placeholder="Accueil des participants"></div>
          <div class="champ"><label for="jour">Jour</label><input id="jour" v-model="fiche.jour" type="date"></div>
          <div class="champ"><label for="debut">Début</label><input id="debut" v-model="fiche.heure_debut" type="time"></div>
          <div class="champ"><label for="fin">Fin</label><input id="fin" v-model="fiche.heure_fin" type="time"></div>
          <div class="champ"><label for="referent">Référent sur place</label><input id="referent" v-model="fiche.referent" required minlength="2" maxlength="120"></div>
          <template v-if="courante">
            <div class="champ">
              <label for="statut">État</label>
              <select id="statut" v-model="fiche.statut"><option v-for="s in STATUTS" :key="s.cle" :value="s.cle">{{ s.libelle }}</option></select>
            </div>
            <div class="champ">
              <label for="presence">Présence</label>
              <select id="presence" v-model="fiche.presence">
                <option value="a_confirmer">À confirmer</option><option value="present">Présent</option><option value="absent">Absent</option>
              </select>
            </div>
            <div class="champ">
              <label for="heures">Heures faites</label>
              <input id="heures" v-model.number="fiche.heures" type="number" inputmode="decimal" min="0" max="24" step="0.5">
              <span class="aide">« Réalisée » demande « Présent ».</span>
            </div>
          </template>
        </div>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">{{ courante ? 'Enregistrer' : 'Confier la mission' }}</button>
          <button type="button" class="bouton bouton-discret" @click="edite = null">Fermer</button>
        </div>
      </form>

      <form class="filtres" role="search" @submit.prevent="lister()">
        <div class="champ"><label for="q">Bénévole ou mission</label><input id="q" v-model="filtre.q" type="search" maxlength="80"></div>
        <div class="champ"><label for="filtre-jour">Jour des missions</label><input id="filtre-jour" v-model="filtre.jour" type="date"></div>
        <div class="champ">
          <label for="filtre-statut">État des missions</label>
          <select id="filtre-statut" v-model="filtre.statut">
            <option value="">Tous</option>
            <option v-for="s in STATUTS" :key="s.cle" :value="s.cle">{{ s.libelle }}</option>
            <option value="annulee">Annulée</option>
          </select>
        </div>
        <div class="champ">
          <label for="filtre-genre">Type de mission</label>
          <select id="filtre-genre" v-model="filtre.genre"><option value="">Tous</option><option value="physique">Terrain</option><option value="digitale">Digitale</option></select>
        </div>
        <button type="submit" class="bouton bouton-secondaire">Filtrer</button>
      </form>

      <p v-if="charge && !missions.length" class="aide">Aucune mission ici.</p>
      <div class="liste-cartes">
        <article v-for="m in missions" :key="m.id" class="carte ligne" :class="{ annulee: m.statut === 'annulee' }">
          <header>
            <h3>{{ m.benevole }}</h3>
            <span class="pastille" :class="{ 'pastille-succes': m.statut === 'realisee', 'pastille-attente': m.statut === 'proposee', 'pastille-danger': m.statut === 'annulee' }">{{ m.libelle_statut }}</span>
          </header>
          <p>{{ m.titre }}<template v-if="m.genre === 'digitale'"> · mission digitale</template></p>
          <p class="aide">
            {{ jourLong(m.jour) }} {{ creneau(m.heure_debut, m.heure_fin) }}
            <template v-if="m.genre === 'physique'">
              · référent : {{ m.referent }} · le bénévole {{ reponse(m) }}
              <template v-if="m.statut === 'realisee'"> · {{ m.libelle_presence }}<template v-if="m.heures !== null">, {{ m.heures }} h</template></template>
            </template>
          </p>
          <!-- L'attestation se remet aussi une fois la campagne clôturée. -->
          <div v-if="m.statut !== 'annulee' && (campagne?.ouverte || m.statut === 'realisee')" class="boutons">
            <button v-if="campagne?.ouverte && m.genre === 'physique'" type="button" class="bouton bouton-discret" @click="editer(m)">Modifier, noter la présence</button>
            <button v-if="m.statut === 'realisee'" type="button" class="bouton bouton-discret" @click="attestation(m)">Attestation (PDF)</button>
            <template v-if="campagne?.ouverte && m.statut !== 'realisee'">
              <button type="button" class="bouton" :class="annule === m.id ? 'bouton-danger bouton-petit' : 'bouton-discret'" @click="annuler(m)">{{ annule === m.id ? 'Oui, annuler cette mission' : 'Annuler' }}</button>
              <button v-if="annule === m.id" type="button" class="bouton bouton-discret" @click="annule = null">Non</button>
            </template>
          </div>
        </article>
      </div>
      <div v-if="suivant" class="boutons suite"><button type="button" class="bouton bouton-secondaire" @click="lister(true)">Afficher la suite</button></div>
    </AccesRole>
  </section>
</template>

<style scoped>
h2 { margin: 0; }
.filtres { display: grid; gap: 0 12px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 170px), 1fr)); align-items: end; margin-bottom: 8px; }
.filtres .bouton { margin-bottom: 1rem; }
.annulee { background: var(--fond-doux); box-shadow: none; }
.suite { justify-content: center; margin-top: 14px; }
</style>
