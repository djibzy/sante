<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'
import type { Campagne, Cycle, PointDuJour } from '~/types/campagnes'

// Préparer : les étapes, chacune avec son état et son bouton, puis les accords et le lancement.
// Passer à « Prête » ou « En cours » exige tous les prérequis ; après, cette page sert peu.
const { reference, campagne, chargerCampagne } = useCampagne()
useSeoMeta({ title: 'Préparer' })
const { appeler } = useApiCampagnes()
const { quandPret, pilote, moi } = useMoi()
// Le propriétaire seul supprime définitivement une campagne qui a servi, en retapant sa référence.
const proprietaire = computed(() => moi.value?.role === 'proprietaire')
const suppressionOuverte = ref(false)
const confirmation = ref('')
const erreur = ref('')
const message = ref('')
const envoi = ref(false)
const confirme = ref<Cycle | null>(null)
const point = ref<PointDuJour | null>(null)
const accords = reactive({
  validation_direction: false, validation_medicale: false, validation_structure: false,
  relecteur_clinique: '', reference_validations: '',
})

const CLOTURER = 'Clôturer ? Activités, missions et relevés ne pourront plus être modifiés. Le plan, les indicateurs et l\'évaluation restent ouverts jusqu\'à l\'archivage. Vous pourrez la rouvrir tant qu\'elle n\'est pas archivée.'
const SUITES: Record<Cycle, { vers: Cycle; libelle: string; grave?: string; discret?: boolean }[]> = {
  brouillon: [{ vers: 'pret', libelle: 'Déclarer la campagne prête' }],
  pret: [
    { vers: 'en_cours', libelle: 'Lancer la campagne' },
    { vers: 'brouillon', libelle: 'Revenir au brouillon', discret: true },
  ],
  en_cours: [
    { vers: 'en_pause', libelle: 'Mettre en pause', grave: 'Mettre en pause ? Les bénévoles ne pourront plus prendre de nouvelle mission et ne recevront plus de rappel, jusqu\'à la réactivation.' },
    { vers: 'cloturee', libelle: 'Clôturer la campagne', grave: CLOTURER },
  ],
  en_pause: [
    { vers: 'en_cours', libelle: 'Réactiver la campagne' },
    { vers: 'cloturee', libelle: 'Clôturer la campagne', grave: CLOTURER },
  ],
  cloturee: [
    { vers: 'en_cours', libelle: 'Rouvrir la campagne', discret: true, grave: 'Rouvrir cette campagne ? Les missions et les relevés seront de nouveau ouverts.' },
    { vers: 'archivee', libelle: 'Archiver', grave: 'Archiver cette campagne clôturée ? Elle ne pourra plus être rouverte.' },
  ],
  archivee: [],
}
const suites = computed(() => (campagne.value ? SUITES[campagne.value.cycle] : []))
const bloque = (vers: Cycle) => ['pret', 'en_cours'].includes(vers) && !campagne.value?.prerequis?.pret

interface Etape { nom: string; aide: string; etat: 'fait' | 'manque' | ''; lien: RouteLocationRaw }
/** Un contrôle du lancement : fait, à faire, ou rien s'il ne concerne pas cette campagne. */
const manquants = (...cles: string[]) => (campagne.value?.prerequis?.controles ?? []).filter(c => cles.includes(c.cle) && !c.ok)
const accordsFaits = computed(() => !manquants('direction', 'reference', 'relecture', 'structure').length)
const etapes = computed<Etape[]>(() => {
  const c = campagne.value
  if (!c) return []
  const vers = (r: Rubrique) => adresseRubrique(reference.value, r)
  const suivi = !!c.prerequis // la direction seule voit les prérequis
  const etape = (nom: string, cles: string[], lien: RouteLocationRaw, aide: string): Etape => {
    const reste = manquants(...cles)
    return { nom, lien, etat: !suivi ? '' : reste.length ? 'manque' : 'fait', aide: reste.length ? `Il manque : ${reste.map(r => r.libelle.toLowerCase()).join(' ; ')}.` : aide }
  }
  const libre = (r: Rubrique, aide: string): Etape => ({ nom: RUBRIQUES[r].nom, lien: vers(r), etat: '', aide })
  const aValider = point.value?.contenus.a_valider ?? 0
  return [
    ...(pilote.value && c.ouverte ? [etape('Cadrage', ['cadrage', 'dates', 'canaux'], vers('cadrage'), 'Objectif, public, dates, canaux, logo, couleur et mot-dièse.')] : []),
    ...(pilote.value
      ? [{ ...libre('textes', aValider ? `${aValider} à valider.` : 'Les messages, leurs versions et leur relecture.'), etat: aValider ? 'manque' as const : '' as const }]
      : []),
    ...(c.mode !== 'digitale' ? [etape('Activités de terrain', ['lieux'], vers('activites'), 'Les séances, leurs lieux et leurs horaires.')] : []),
    libre('plan', 'Qui fait quoi, pour quand, et les risques.'),
    libre('fichiers', 'Vidéos, affiches, sons et documents, rangés par réseau et par jour.'),
    libre('bibliotheque', 'Ce que bénévoles et partenaires peuvent lire et télécharger.'),
    ...(pilote.value ? [libre('moyens', 'Le budget, les soutiens promis et reçus.')] : []),
  ]
})

function recopier(c: Campagne | null) {
  if (!c) return
  Object.assign(accords, {
    validation_direction: c.validation_direction ?? false,
    validation_medicale: c.validation_medicale ?? false,
    validation_structure: c.validation_structure ?? false,
    relecteur_clinique: c.relecteur_clinique ?? '',
    reference_validations: c.reference_validations ?? '',
  })
}
watch(campagne, recopier)

async function ecrire(chemin: string, method: 'PUT' | 'POST', body: Record<string, unknown>, fait: string) {
  if (!campagne.value) return
  erreur.value = message.value = ''
  envoi.value = true
  try {
    campagne.value = await appeler<Campagne>(`/api/v1/campagnes/${reference.value}${chemin}`, {
      method, body: { ...body, revision_attendue: campagne.value.revision },
    })
    message.value = fait
  } catch (e) {
    erreur.value = messageApi(e)
    if (estConflit(e)) await chargerCampagne()
  } finally {
    envoi.value = false
    confirme.value = null
  }
}

const consigner = () => ecrire('/validations', 'PUT', { ...accords }, 'Accords consignés.')

function avancer(suite: { vers: Cycle; libelle: string; grave?: string }) {
  if (suite.grave && confirme.value !== suite.vers) {
    confirme.value = suite.vers
    return
  }
  return ecrire('/cycle', 'POST', { cycle: suite.vers }, 'État de la campagne mis à jour.')
}


async function copier() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    const copie = await appeler<Campagne>(`/api/v1/campagnes/${reference.value}/copie`, { method: 'POST' })
    await navigateTo(adresseRubrique(copie.reference, 'cadrage', { copie: reference.value }))
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

async function supprimer() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/campagnes/${reference.value}`, { method: 'DELETE' })
    await navigateTo({ path: '/campagnes', query: { supprimee: reference.value } })
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

async function supprimerDefinitivement() {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/campagnes/${reference.value}/suppression-definitive`, {
      method: 'POST', body: { confirmation: confirmation.value },
    })
    await navigateTo({ path: '/campagnes', query: { supprimee: reference.value } })
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

quandPret(async () => {
  await chargerCampagne()
  recopier(campagne.value)
  if (!pilote.value) return
  try {
    point.value = await appeler<PointDuJour>(`/api/v1/campagnes/${reference.value}/pilotage`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}, COORDINATION)
</script>

<template>
  <div class="rubrique">
    <AccesRole :roles="COORDINATION">
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <template v-if="campagne">
        <h2 class="titre">Préparer la campagne</h2>
        <ol class="etapes">
          <li v-for="e in etapes" :key="e.nom" class="carte">
            <span class="marque" :class="{ fait: e.etat === 'fait', manque: e.etat === 'manque' }" aria-hidden="true">{{ e.etat === 'fait' ? '✓' : e.etat === 'manque' ? '!' : '·' }}</span>
            <span class="quoi">
              <strong>{{ e.nom }}</strong>
              <span class="aide">{{ e.aide }}</span>
            </span>
            <NuxtLink :to="e.lien" class="bouton bouton-secondaire bouton-petit" :aria-label="`Ouvrir : ${e.nom}`">Ouvrir</NuxtLink>
          </li>
        </ol>

        <template v-if="pilote && campagne.prerequis">
          <details v-if="campagne.ouverte" id="accords" class="carte volet" :open="!accordsFaits">
            <summary>Accords obtenus{{ accordsFaits ? ' : consignés' : ' : à consigner' }}</summary>
          <form v-if="campagne.ouverte" class="fiche-interne" @submit.prevent="consigner">
            <p class="rappel">Cochez ce qui a réellement été décidé, et citez où la décision est écrite. Ces cases n'ont de valeur que si la référence existe.</p>
            <label class="case">
              <input v-model="accords.validation_direction" type="checkbox">
              <span>La direction approuve le lancement.</span>
            </label>
            <template v-if="campagne.relecture_clinique_requise">
              <label class="case">
                <input v-model="accords.validation_medicale" type="checkbox">
                <span>Le fond a été relu par un professionnel désigné.</span>
              </label>
              <div class="champ">
                <label for="relecteur">Nom du relecteur</label>
                <input id="relecteur" v-model="accords.relecteur_clinique" maxlength="120" placeholder="Dr …">
              </div>
            </template>
            <label v-if="campagne.structure" class="case">
              <input v-model="accords.validation_structure" type="checkbox">
              <span>{{ campagne.structure.nom }} approuve le périmètre.</span>
            </label>
            <div class="champ">
              <label for="reference-accords">Référence des décisions</label>
              <input id="reference-accords" v-model="accords.reference_validations" maxlength="200" placeholder="Compte rendu du 28 novembre">
            </div>
            <div class="boutons"><button type="submit" class="bouton bouton-secondaire" :disabled="envoi">Consigner les accords</button></div>
          </form>
          </details>

          <div class="carte fiche">
            <h2>État : {{ campagne.libelle_cycle }}</h2>
            <p v-if="campagne.cycle === 'brouillon'">En brouillon, rien n'est proposé aux bénévoles. « Prête » fige les prérequis ; « En cours » ouvre les missions.</p>
            <p v-else-if="campagne.cycle === 'pret'">La campagne est prête. Lancez-la le jour où les missions commencent.</p>
            <p v-else-if="campagne.cycle === 'en_cours'">La campagne est en cours : missions, relevés et relectures sont ouverts.</p>
            <p v-else-if="campagne.cycle === 'en_pause'">La campagne est en pause : les bénévoles ne prennent plus de nouvelle mission et ne reçoivent plus de rappel. Vous continuez de préparer ; réactivez-la quand vous êtes prêts.</p>
            <p v-else-if="campagne.cycle === 'cloturee'">La campagne est clôturée : activités, missions et relevés ne changent plus. Le plan, les indicateurs et l'évaluation se complètent encore, jusqu'à l'archivage.</p>
            <p v-else>La campagne est archivée : elle ne reçoit plus de modification. Son bilan et son rapport restent consultables.</p>
            <p v-if="!campagne.prerequis.pret && ['brouillon', 'pret'].includes(campagne.cycle)" class="aide">
              Il manque : {{ campagne.prerequis.manquants.join(' ; ') }}.
            </p>
            <p v-if="confirme" class="alerte alerte-info" role="alert">{{ suites.find(s => s.vers === confirme)?.grave }}</p>
            <div class="boutons">
              <button
                v-for="s in suites" :key="s.vers" type="button" class="bouton"
                :class="{ 'bouton-discret': s.discret, 'bouton-danger': confirme === s.vers }"
                :disabled="envoi || bloque(s.vers)" @click="avancer(s)"
              >{{ confirme === s.vers ? 'Oui, confirmer' : s.libelle }}</button>
              <button v-if="confirme" type="button" class="bouton bouton-discret" @click="confirme = null">Annuler</button>
            </div>
          </div>
        </template>

        <details class="carte volet" :open="!pilote">
          <summary>Le cadrage en bref</summary>
          <dl class="definitions">
            <div v-if="campagne.theme"><dt>Thème</dt><dd>{{ campagne.theme }}</dd></div>
            <div><dt>Mode</dt><dd>{{ campagne.mode === 'mixte' ? 'Terrain et digital' : campagne.mode === 'physique' ? 'Terrain' : 'Digital' }}</dd></div>
            <div><dt>Objectif</dt><dd>{{ campagne.objectif || 'À préciser' }}</dd></div>
            <div><dt>Changement attendu</dt><dd>{{ campagne.changement || 'À préciser' }}</dd></div>
            <div><dt>Public visé</dt><dd>{{ campagne.public || 'À préciser' }}<template v-if="campagne.taille_audience"> (environ {{ nombre(campagne.taille_audience) }})</template></dd></div>
            <div v-if="campagne.mode !== 'digitale'"><dt>Lieux de terrain</dt><dd>{{ campagne.lieux || 'À préciser' }}</dd></div>
            <div v-if="campagne.mode !== 'physique'"><dt>Canaux</dt><dd>{{ campagne.canaux.join(', ') || 'À préciser' }}</dd></div>
            <div v-if="campagne.langues"><dt>Langues</dt><dd>{{ campagne.langues }}</dd></div>
            <div v-if="campagne.constat"><dt>Situation de départ</dt><dd>{{ campagne.constat }}<template v-if="campagne.sources_constat"> ({{ campagne.sources_constat }})</template></dd></div>
            <div v-if="campagne.structure"><dt>Structure</dt><dd>{{ campagne.structure.nom }}</dd></div>
            <div><dt>Relecture par un professionnel</dt><dd>{{ campagne.relecture_clinique_requise ? 'Exigée' : 'Non exigée' }}</dd></div>
            <div v-if="campagne.conservation_jusqu_au"><dt>Données nominatives modifiables jusqu'au</dt><dd>{{ formaterDate(campagne.conservation_jusqu_au) }}</dd></div>
            <div v-if="pilote"><dt>Espace partenaire</dt><dd>{{ campagne.portail_partenaire ? 'Ouvert' : 'Fermé' }}<template v-if="campagne.objectif_partenaire"> · {{ campagne.objectif_partenaire }}</template></dd></div>
          </dl>
        </details>

        <div v-if="pilote" class="carte fiche">
          <h2>Voir la campagne comme…</h2>
          <p class="rappel">L'écran d'un bénévole et celui d'un partenaire, tels qu'ils les voient aujourd'hui. Lecture seule : rien n'y est enregistré.</p>
          <div class="boutons">
            <NuxtLink :to="`/benevole/aujourdhui?apercu=${reference}`" class="bouton bouton-secondaire bouton-petit">Voir comme un bénévole</NuxtLink>
            <NuxtLink :to="`/partenaire?apercu=${reference}`" class="bouton bouton-secondaire bouton-petit">Voir comme un partenaire</NuxtLink>
          </div>
        </div>

        <details v-if="pilote && campagne.prerequis && (moi?.toutes_campagnes || campagne.cycle === 'brouillon' || proprietaire)" class="carte volet">
          <summary>Copier ou supprimer la campagne</summary>
          <template v-if="moi?.toutes_campagnes">
            <div class="boutons suppression"><button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="copier">Copier cette campagne</button></div>
            <p class="aide">Pour repartir de celle-ci : le cadrage, les activités et les textes se recopient dans un brouillon, sans dates, sans bénévoles et sans accords.</p>
          </template>
          <div v-if="campagne.cycle === 'brouillon'" class="boutons suppression">
            <BoutonSupprimer
              libelle="Supprimer cette campagne…" :envoi="envoi"
              question="Supprimer ce brouillon, avec ses activités, ses contenus et ses plans ?" @confirmer="supprimer"
            />
          </div>
          <p v-if="campagne.cycle === 'brouillon'" class="aide">Un brouillon créé par erreur se supprime tant qu'il n'a ni mission, ni accès, ni demande en attente.</p>
          <div v-if="proprietaire" class="suppression">
            <button v-if="!suppressionOuverte" type="button" class="bouton bouton-discret" @click="suppressionOuverte = true">Supprimer définitivement cette campagne…</button>
            <form v-else class="definitive" @submit.prevent="supprimerDefinitivement">
              <p class="alerte alerte-erreur" role="alert">
                <strong>Sans retour.</strong> La campagne part avec ses missions, relevés, activités, publications, fichiers,
                budget, partenariats, indicateurs et messages. Les bénévoles restent : leurs fiches dans l'annuaire et leurs comptes.
              </p>
              <div class="champ">
                <label for="confirmation-suppression">Pour confirmer, retapez la référence : <strong>{{ campagne.reference }}</strong></label>
                <input id="confirmation-suppression" v-model="confirmation" maxlength="40" autocomplete="off">
              </div>
              <div class="boutons">
                <button type="submit" class="bouton bouton-danger" :disabled="envoi || confirmation.trim().toUpperCase() !== campagne.reference.toUpperCase()">Supprimer définitivement</button>
                <button type="button" class="bouton bouton-discret" @click="suppressionOuverte = false; confirmation = ''">Annuler</button>
              </div>
            </form>
          </div>
        </details>
      </template>
    </AccesRole>
  </div>
</template>

<style scoped>
.titre { margin: 0 0 8px; font-size: 1.25rem; }
.etapes { list-style: none; margin: 0 0 16px; padding: 0; display: grid; gap: 8px; }
.etapes li { display: flex; align-items: center; gap: 12px; padding: 10px 12px; }
.marque { flex: none; display: grid; place-items: center; width: 28px; height: 28px; border-radius: 50%; background: var(--fond-doux); color: var(--texte-doux); font-weight: 800; }
.marque.fait { background: var(--primaire-clair); color: var(--primaire-fonce); }
.marque.manque { background: #fdf0d5; color: #7a4f00; }
.quoi { flex: 1; min-width: 0; display: grid; }
.etapes .bouton { flex: none; }
.volet { margin-bottom: 16px; }
.volet summary { min-height: 28px; font-weight: 700; cursor: pointer; }
.volet[open] summary { margin-bottom: 10px; }
.volet .champ { max-width: 480px; }
.suppression { margin-top: 10px; padding-top: 10px; border-top: 1px dashed var(--bordure); }
</style>
