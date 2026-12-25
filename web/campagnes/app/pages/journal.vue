<script setup lang="ts">
import type { EntreeJournal, PageJournal } from '~/types/campagnes'

// Le journal d'audit : chaque écriture sensible y laisse une ligne (qui, quoi, sur quelle fiche,
// quand), jamais le contenu de la fiche. Le propriétaire seul le lit ; personne ne le corrige.
useSeoMeta({ title: 'Journal', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret } = useMoi()
const PROPRIETAIRE = ['proprietaire' as const]
const entrees = ref<EntreeJournal[]>([])
const familles = ref<{ cle: string; libelle: string }[]>([])
const suivant = ref<string | null>(null)
const charge = ref(false)
const envoi = ref(false)
const erreur = ref('')
const filtres = reactive({ famille: '', campagne: '', du: '', au: '' })

async function lister(suite = false) {
  erreur.value = ''
  envoi.value = true
  try {
    const query: Record<string, string> = {}
    for (const [cle, valeur] of Object.entries(filtres)) if (valeur.trim()) query[cle] = valeur.trim()
    if (suite && suivant.value) query.apres = suivant.value
    const page = await appeler<PageJournal>('/api/v1/journal', { query })
    entrees.value = suite ? [...entrees.value, ...page.entrees] : page.entrees
    suivant.value = page.suivant
    if (page.familles) familles.value = page.familles
    charge.value = true
  } catch (e) {
    erreur.value = messageApi(e)
    if (!suite) entrees.value = []
  } finally {
    envoi.value = false
  }
}

function effacerFiltres() {
  Object.assign(filtres, { famille: '', campagne: '', du: '', au: '' })
  return lister()
}

const IDENTIFIANT = /^[0-9a-f]{8}-[0-9a-f]{4}-/
/** Un identifiant technique se montre abrégé ; une référence (CA-150, AT-150-…) en entier. */
const abrege = (valeur: string) => (IDENTIFIANT.test(valeur) ? `${valeur.slice(0, 8)}…` : valeur)
const enClair = (cle: string) => cle.replaceAll('_', ' ')
const filtre = computed(() => Object.values(filtres).some(v => v.trim()))

quandPret(() => lister(), PROPRIETAIRE)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="PROPRIETAIRE">
      <div class="entete-page"><h1>Journal</h1></div>
      <p class="rappel">
        Chaque création, modification, export ou effacement laisse ici une ligne : qui, quoi, sur quelle fiche, quand.
        Le journal ne contient jamais le contenu d'une fiche et ne se corrige pas. Vous êtes la seule personne à le lire.
      </p>
      <form class="carte filtres" @submit.prevent="lister()">
        <div class="grille-champs">
          <div class="champ">
            <label for="famille">Sujet</label>
            <select id="famille" v-model="filtres.famille">
              <option value="">Tous les sujets</option>
              <option v-for="f in familles" :key="f.cle" :value="f.cle">{{ f.libelle }}</option>
            </select>
          </div>
          <div class="champ">
            <label for="campagne">Campagne</label>
            <input id="campagne" v-model="filtres.campagne" type="text" maxlength="20" placeholder="CA-101" autocomplete="off">
          </div>
          <div class="champ">
            <label for="du">Du</label>
            <ChampDate id="du" v-model="filtres.du" />
          </div>
          <div class="champ">
            <label for="au">Au</label>
            <ChampDate id="au" v-model="filtres.au" />
          </div>
        </div>
        <div class="boutons">
          <button type="submit" class="bouton" :disabled="envoi">Afficher</button>
          <button v-if="filtre" type="button" class="bouton bouton-discret" :disabled="envoi" @click="effacerFiltres">Tout afficher</button>
        </div>
      </form>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="charge && !entrees.length && !erreur" class="aide">Aucune ligne pour ces critères.</p>
      <div v-if="entrees.length" class="tableau-defilant">
        <table class="tableau journal">
          <thead>
            <tr><th scope="col">Quand</th><th scope="col">Quoi</th><th scope="col">Qui</th><th scope="col">Précisions</th></tr>
          </thead>
          <tbody>
            <tr v-for="e in entrees" :key="e.id">
              <td class="quand">{{ instantPrecis(e.le) }}</td>
              <td>
                <strong>{{ e.libelle }}</strong>
                <span class="aide objet">
                  <template v-if="e.campagne">{{ e.nom_campagne || e.campagne }}</template>
                  <template v-if="e.objet && e.objet !== e.campagne"><template v-if="e.campagne"> · </template>{{ e.nom_objet || e.objet_type }}<span v-if="!e.nom_objet" :title="e.objet"> {{ abrege(e.objet) }}</span></template>
                </span>
              </td>
              <td>
                {{ e.qui }}
                <span v-if="e.libelle_role" class="aide objet">{{ e.libelle_role }}</span>
              </td>
              <td class="precisions">
                <span v-for="d in e.details" :key="d.cle" class="precision">{{ enClair(d.cle) }} : <span :title="d.valeur">{{ abrege(d.valeur) || '–' }}</span></span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="suivant" class="boutons suite">
        <button type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="lister(true)">Afficher la suite</button>
      </div>
    </AccesRole>
  </section>
</template>

<style scoped>
.filtres { padding: 16px; margin-bottom: 16px; }
.journal .quand { white-space: nowrap; color: var(--texte-doux); }
.objet { display: block; margin: 0; }
.precisions { font-size: 0.88rem; color: var(--texte-doux); overflow-wrap: anywhere; }
.precision { display: inline-block; margin: 0 10px 2px 0; }
.suite { justify-content: center; margin-top: 14px; }
/* Sur un téléphone, chaque ligne devient une petite fiche : rien à faire défiler de côté. */
@media (max-width: 719px) {
  .journal thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
  .journal tr { display: block; padding: 10px 0; border-bottom: 1px solid var(--bordure); }
  .journal td { display: block; padding: 1px 0; border: 0; }
}
</style>
