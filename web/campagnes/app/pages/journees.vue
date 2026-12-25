<script setup lang="ts">
import type { Journee, Journees } from '~/types/campagnes'

// Le répertoire des journées mondiales de la santé : quand chacune revient, ce que l'équipe y a
// déjà fait, et de quoi ouvrir une campagne dessus. La direction retient celles qui comptent pour
// l'équipe ; le responsable des bénévoles les lit.
useSeoMeta({ title: 'Journées mondiales de la santé', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { moi, quandPret, pilote } = useMoi()
const repertoire = ref<Journees | null>(null)
const erreur = ref('')
const envoi = ref(false)
const filtre = ref('Toutes')
const choisie = ref('')
const RETENUES = 'Retenues'

const peutRetenir = computed(() => pilote.value && !!moi.value?.toutes_campagnes)
const peutOuvrir = peutRetenir

async function charger() {
  erreur.value = ''
  try {
    repertoire.value = await appeler<Journees>('/api/v1/reference/journees')
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

/** De la plus proche à la plus lointaine. */
const parDelai = computed(() =>
  [...(repertoire.value?.journees ?? [])].sort((a, b) => a.dans_jours - b.dans_jours || a.nom.localeCompare(b.nom)),
)
const prochaines = computed(() => parDelai.value.slice(0, 3))
const filtres = computed(() => ['Toutes', RETENUES, ...(repertoire.value?.themes ?? [])])
const visibles = computed(() =>
  parDelai.value.filter(j => filtre.value === 'Toutes' || (filtre.value === RETENUES ? j.retenue : j.theme === filtre.value)),
)
/** Groupées par mois, dans l'ordre où elles reviennent. */
const parMois = computed(() => {
  const groupes: { cle: string; libelle: string; journees: Journee[] }[] = []
  for (const j of visibles.value) {
    const cle = j.prochaine.slice(0, 7)
    let groupe = groupes.at(-1)
    if (groupe?.cle !== cle) {
      groupe = { cle, libelle: `${j.nom_mois.charAt(0).toUpperCase()}${j.nom_mois.slice(1)} ${cle.slice(0, 4)}`, journees: [] }
      groupes.push(groupe)
    }
    groupe.journees.push(j)
  }
  return groupes
})
const selection = computed(() => parDelai.value.find(j => j.cle === choisie.value) ?? parDelai.value[0] ?? null)

function jourDe(j: Journee) {
  return Number(j.prochaine.slice(8, 10))
}
const MOIS_COURTS = ['janv', 'févr', 'mars', 'avr', 'mai', 'juin', 'juil', 'août', 'sept', 'oct', 'nov', 'déc']
function moisCourt(j: Journee) {
  return MOIS_COURTS[j.mois - 1]
}
function quand(j: Journee) {
  if (j.dans_jours === 0) return "Aujourd'hui"
  if (j.dans_jours === 1) return 'Demain'
  return `Dans ${j.dans_jours} jours`
}
/** « 25 avril 2027 », ou la période dite (« Du 1er au 7 août 2027 ») pour une semaine ou un mois. */
function dateLongue(j: Journee) {
  return `${j.date} ${j.prochaine.slice(0, 4)}`
}

function choisir(j: Journee) {
  choisie.value = j.cle
  if (import.meta.client && window.matchMedia('(max-width: 900px)').matches) {
    nextTick(() => document.getElementById('journee-choisie')?.scrollIntoView({ block: 'start' }))
  }
}

async function basculer(j: Journee) {
  erreur.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/reference/journees/${j.cle}/retenue`, { method: 'PUT', body: { retenue: !j.retenue } })
    j.retenue = !j.retenue
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

quandPret(() => charger(), COORDINATION, ['cadrage', 'publications', 'benevoles'])
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION" :espaces="['cadrage', 'publications', 'benevoles']">
      <div class="entete-page"><h1>Journées mondiales de la santé</h1></div>
      <p class="rappel">
        Les dates à ne pas manquer. Choisissez une journée pour voir quand elle revient, ce que l'équipe y a déjà fait,
        et ouvrir une campagne dessus.
      </p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>

      <template v-if="repertoire">
        <ul class="prochaines" aria-label="Les trois prochaines">
          <li v-for="j in prochaines" :key="j.cle">
            <button type="button" class="carte prochaine" @click="choisir(j)">
              <span class="pastille pastille-succes">{{ quand(j) }}</span>
              <span class="prochaine-nom">{{ j.nom }}</span>
              <span class="aide">{{ dateLongue(j) }} · {{ j.theme }}</span>
            </button>
          </li>
        </ul>

        <div class="disposition">
          <div class="liste-journees">
            <div class="filtres-themes" role="group" aria-label="Filtrer par thème">
              <button
                v-for="f in filtres" :key="f" type="button" class="filtre"
                :class="{ actif: filtre === f }" :aria-pressed="filtre === f" @click="filtre = f"
              >{{ f }}</button>
            </div>
            <p v-if="!visibles.length" class="aide">
              {{ filtre === RETENUES ? "Aucune journée n'est encore retenue pour l'équipe." : 'Aucune journée pour ce thème.' }}
            </p>
            <div v-for="g in parMois" :key="g.cle" class="mois">
              <h2>{{ g.libelle }}</h2>
              <ul>
                <li v-for="j in g.journees" :key="j.cle">
                  <button
                    type="button" class="journee" :class="{ choisie: selection?.cle === j.cle }"
                    :aria-pressed="selection?.cle === j.cle" @click="choisir(j)"
                  >
                    <span class="quantieme" aria-hidden="true">
                      <span class="jour">{{ jourDe(j) }}</span><span class="mois-court">{{ moisCourt(j) }}</span>
                    </span>
                    <span class="texte">
                      <strong>{{ j.nom }}</strong>
                      <span class="aide">{{ j.date }} · {{ j.theme }}</span>
                    </span>
                    <span v-if="j.retenue" class="pastille pastille-attente retenue">Retenue par l'équipe</span>
                  </button>
                </li>
              </ul>
            </div>
          </div>

          <aside v-if="selection" id="journee-choisie" class="carte fiche-journee" aria-live="polite">
            <p class="date-choisie">{{ dateLongue(selection) }}</p>
            <h2>{{ selection.nom }}</h2>
            <p class="aide">{{ selection.theme }}</p>
            <div class="delai">
              <span>Prochaine date</span><strong>{{ quand(selection) }}</strong>
            </div>
            <div>
              <h3>Thème de l'année</h3>
              <p class="aide">{{ repertoire.note }}</p>
            </div>
            <div>
              <h3>Campagnes de l'équipe à cette date</h3>
              <ul v-if="selection.campagnes.length" class="liees">
                <li v-for="c in selection.campagnes" :key="c.reference">
                  <NuxtLink :to="`/campagnes/${c.reference}`">
                    <strong>{{ c.nom }}</strong><span class="aide">{{ c.annee }}</span>
                  </NuxtLink>
                </li>
              </ul>
              <p v-else class="aide">Aucune campagne ne couvrait encore cette date.</p>
            </div>
            <div class="actions-journee">
              <NuxtLink v-if="peutOuvrir" :to="{ path: '/campagnes/nouvelle', query: { journee: selection.cle } }" class="bouton">
                Créer une campagne pour cette journée
              </NuxtLink>
              <button v-if="peutRetenir" type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="basculer(selection)">
                {{ selection.retenue ? 'Ne plus retenir cette journée' : "Retenir cette journée pour l'équipe" }}
              </button>
            </div>
          </aside>
        </div>
      </template>
      <p v-else-if="!erreur" class="aide">Chargement…</p>
    </AccesRole>
  </section>
</template>

<style scoped>
h1 { font-size: 1.6rem; }
.prochaines { list-style: none; margin: 0 0 20px; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 14px; }
.prochaine { width: 100%; height: 100%; text-align: left; display: flex; flex-direction: column; gap: 8px; padding: 16px; font: inherit; color: inherit; cursor: pointer; border: 1px solid var(--bordure); }
.prochaine:hover { border-color: var(--primaire); }
.prochaine .pastille { align-self: flex-start; }
.prochaine-nom { font-size: 1.15rem; font-weight: 700; line-height: 1.3; }
.disposition { display: flex; flex-wrap: wrap; gap: 24px; align-items: flex-start; }
.liste-journees { flex: 999 1 520px; min-width: 0; }
.fiche-journee { flex: 1 1 300px; min-width: 0; padding: 20px; border-top: 6px solid var(--accent); display: flex; flex-direction: column; gap: 14px; scroll-margin-top: 16px; }
.filtres-themes { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }
.filtre { min-height: 44px; padding: 0 16px; border-radius: 999px; border: 1px solid var(--bordure); background: var(--surface); color: var(--texte); font: inherit; font-weight: 600; cursor: pointer; }
.filtre.actif { background: var(--primaire); border-color: var(--primaire); color: #fff; }
.mois h2 { font-size: 1.15rem; margin: 18px 0 8px; }
.mois ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.journee { width: 100%; min-height: 60px; display: flex; align-items: center; gap: 14px; padding: 10px 14px; text-align: left; font: inherit; color: inherit; background: var(--surface); border: 1px solid var(--bordure); border-radius: var(--rayon); cursor: pointer; }
.journee:hover { border-color: var(--primaire); }
.journee.choisie { background: var(--primaire-clair); border: 2px solid var(--primaire); }
.quantieme { width: 48px; flex-shrink: 0; display: flex; flex-direction: column; align-items: center; line-height: 1.1; }
.quantieme .jour { font-size: 1.4rem; font-weight: 700; }
.mois-court { font-size: 0.75rem; font-weight: 700; color: var(--texte-doux); text-transform: uppercase; }
.texte { flex-grow: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.retenue { font-size: 0.8rem; }
@media (max-width: 520px) {
  .journee { flex-wrap: wrap; }
  .texte { flex-basis: calc(100% - 62px); }
  .retenue { margin-left: 62px; }
}
.date-choisie { margin: 0; font-size: 0.85rem; font-weight: 700; color: var(--accent-texte); text-transform: uppercase; letter-spacing: 0.04em; }
.fiche-journee h2 { margin: 0; font-size: 1.4rem; line-height: 1.25; }
.fiche-journee h3 { margin: 0 0 4px; font-size: 0.9rem; color: var(--texte-doux); }
.fiche-journee p { margin: 0; }
.delai { display: flex; justify-content: space-between; gap: 12px; padding: 10px 14px; border-radius: 12px; background: var(--primaire-clair); }
.delai strong { color: var(--primaire-fonce); white-space: nowrap; }
.liees { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.liees a { display: flex; justify-content: space-between; gap: 12px; padding: 8px 12px; border-radius: 10px; background: var(--fond-doux); color: var(--texte); text-decoration: none; }
.actions-journee { display: flex; flex-direction: column; gap: 10px; }
.actions-journee .bouton { justify-content: center; text-align: center; }
</style>
