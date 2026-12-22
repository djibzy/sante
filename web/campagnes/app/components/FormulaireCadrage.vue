<script setup lang="ts">
import type { Structure } from '~/types/campagnes'
import type { Cadrage } from '~/utils/cadrage'
import type { Copie } from '~/composables/useBrouillons'

// Le cadrage d'une campagne : pour qui, où, quand, pour changer quoi. Des textes courts
// (200 caractères), jamais d'information sur la santé d'une personne.
// `reprise` nomme la copie de reprise de ce formulaire (voir useBrouillons) : la page l'oublie
// une fois le cadrage enregistré.
const props = defineProps<{ initial: Cadrage; structures: Structure[]; libelle: string; envoi: boolean; reprise?: string }>()
const emit = defineEmits<{ enregistrer: [cadrage: Cadrage] }>()
const fiche = reactive<Cadrage>({ ...props.initial })

const { lire, garder, oublier } = useBrouillons()
const retrouvee = ref<Copie<Cadrage> | null>(null)
const touche = ref(false)
let attente: ReturnType<typeof setTimeout> | undefined

/** La copie gardée dans ce navigateur, si elle dit autre chose que le formulaire affiché. */
function chercher() {
  retrouvee.value = null
  if (!props.reprise) return
  const copie = lire<Cadrage>(props.reprise)
  if (!copie) return
  const gardee: Cadrage = { ...cadrageVide(), ...copie.saisie }
  const differe = (Object.keys(cadrageVide()) as (keyof Cadrage)[]).some(champ => gardee[champ] !== fiche[champ])
  if (differe) retrouvee.value = { le: copie.le, saisie: gardee }
}
onMounted(chercher)
onBeforeUnmount(() => clearTimeout(attente))
// La page redonne le formulaire après un envoi manqué : tel que saisi, ou dans la version du
// serveur si quelqu'un d'autre l'a modifié entre-temps. La saisie écartée se propose alors.
watch(() => props.initial, (valeur) => {
  Object.assign(fiche, valeur)
  chercher()
})

// Une copie part après chaque saisie de la personne, jamais à l'affichage. Tant qu'une copie
// retrouvée attend sa réponse, rien ne la remplace.
watch(() => ({ ...fiche }), (valeur) => {
  if (!props.reprise || !touche.value || retrouvee.value) return
  clearTimeout(attente)
  attente = setTimeout(() => garder(props.reprise as string, valeur), 500)
})

// Quatre petites étapes plutôt qu'un long formulaire. On peut enregistrer à chacune.
const ETAPES = ['L\'essentiel', 'Où et pour qui', 'But et messages', 'Partenaires et bénévoles']
const etape = ref(0)
const derniere = computed(() => etape.value === ETAPES.length - 1)
const formulaire = ref<HTMLFormElement | null>(null)

async function aller(i: number) {
  etape.value = i
  await nextTick()
  const haut = formulaire.value
  if (haut && haut.getBoundingClientRect().top < 0) haut.scrollIntoView()
}

/** Un champ à corriger peut être dans une étape cachée : on l'ouvre pour le montrer. */
async function montrer(e: Event) {
  const champ = e.target as HTMLInputElement
  const i = Number(champ.closest<HTMLElement>('[data-etape]')?.dataset.etape ?? etape.value)
  if (i === etape.value) return
  e.preventDefault()
  await aller(i)
  champ.reportValidity()
}

/** « Entrée » dans un champ passe à la suite ; il n'enregistre qu'à la dernière étape. */
function entree(e: KeyboardEvent) {
  if (derniere.value || (e.target as HTMLElement).tagName !== 'INPUT') return
  e.preventDefault()
  aller(etape.value + 1)
}

function reprendre() {
  if (retrouvee.value) Object.assign(fiche, retrouvee.value.saisie)
  touche.value = true
  retrouvee.value = null
}

function ecarter() {
  if (props.reprise) oublier(props.reprise)
  retrouvee.value = null
}

function envoyer() {
  clearTimeout(attente)
  // Gardée avant l'envoi : s'il échoue ou si la session s'est fermée, la saisie se retrouve.
  if (props.reprise && touche.value && !retrouvee.value) garder(props.reprise, { ...fiche })
  emit('enregistrer', { ...fiche })
}
</script>

<template>
  <form ref="formulaire" class="carte fiche" @submit.prevent="envoyer" @invalid.capture="montrer" @keydown.enter="entree" @input="touche = true" @change="touche = true">
    <div v-if="retrouvee" class="alerte alerte-info reprise" role="status">
      <p>Une saisie non enregistrée du {{ formaterDateHeure(new Date(retrouvee.le).toISOString()) }} a été retrouvée sur cet appareil.</p>
      <div class="boutons">
        <button type="button" class="bouton bouton-petit" @click="reprendre">Reprendre cette saisie</button>
        <button type="button" class="bouton bouton-discret bouton-petit" @click="ecarter">L'effacer</button>
      </div>
    </div>
    <p class="rappel">Textes courts, 200 caractères au plus. N'écrivez jamais d'information de santé sur une personne.</p>
    <nav class="etapes" aria-label="Étapes du cadrage">
      <button
        v-for="(nom, i) in ETAPES" :key="nom" type="button" :class="{ actif: etape === i }"
        :aria-current="etape === i ? 'step' : undefined" @click="aller(i)"
      ><span class="rang">{{ i + 1 }}</span> {{ nom }}</button>
    </nav>
    <div v-show="etape === 0" data-etape="0">
      <div class="grille-champs">
        <div class="champ large">
          <label for="nom">Nom de la campagne</label>
          <input id="nom" v-model="fiche.nom" required minlength="2" maxlength="200">
        </div>
        <div class="champ large">
          <label for="theme">Thème</label>
          <input id="theme" v-model="fiche.theme" maxlength="200" placeholder="Prévention et dépistage">
        </div>
      </div>
      <fieldset>
        <legend>Mode</legend>
        <div class="choix">
          <label><input v-model="fiche.mode" type="radio" value="mixte"> Terrain et digital</label>
          <label><input v-model="fiche.mode" type="radio" value="physique"> Terrain seulement</label>
          <label><input v-model="fiche.mode" type="radio" value="digitale"> Digital seulement</label>
        </div>
      </fieldset>
      <div class="grille-champs">
        <div class="champ">
          <label for="debut">Début</label>
          <ChampDate id="debut" v-model="fiche.debut_le" />
        </div>
        <div class="champ">
          <label for="fin">Fin</label>
          <ChampDate id="fin" v-model="fiche.fin_le" :min="fiche.debut_le || undefined" />
        </div>
      </div>
    </div>
    <div v-show="etape === 1" data-etape="1">
      <div class="grille-champs">
        <div class="champ">
          <label for="region">Région</label>
          <input id="region" v-model="fiche.region" maxlength="100">
        </div>
        <div class="champ">
          <label for="commune">Commune</label>
          <input id="commune" v-model="fiche.commune" maxlength="100" placeholder="Bamako">
        </div>
        <div v-if="fiche.mode !== 'digitale'" class="champ large">
          <label for="lieux">Lieux de terrain</label>
          <input id="lieux" v-model="fiche.lieux" maxlength="200" placeholder="Lafiabougou, Hamdallaye">
        </div>
        <div class="champ large">
          <label for="public">Public visé</label>
          <input id="public" v-model="fiche.public" maxlength="200" placeholder="Jeunes de 18 à 30 ans">
        </div>
        <div class="champ">
          <label for="audience">Taille estimée du public</label>
          <input id="audience" v-model.number="fiche.taille_audience" type="number" inputmode="numeric" min="0" max="30000000">
        </div>
        <div class="champ">
          <label for="langues">Langues</label>
          <input id="langues" v-model="fiche.langues" maxlength="200" placeholder="Français, bambara">
        </div>
      </div>
    </div>
    <div v-show="etape === 2" data-etape="2">
      <div class="grille-champs">
        <div class="champ large">
          <label for="objectif">Objectif</label>
          <input id="objectif" v-model="fiche.objectif" maxlength="200">
          <span class="aide">Ce que la campagne veut obtenir, en une phrase mesurable.</span>
        </div>
        <div class="champ large">
          <label for="changement">Changement attendu</label>
          <input id="changement" v-model="fiche.changement" maxlength="200">
          <span class="aide">Ce que le public saura ou fera de différent après la campagne.</span>
        </div>
        <div class="champ large">
          <label for="constat">Situation de départ</label>
          <input id="constat" v-model="fiche.constat" maxlength="200" placeholder="Un jeune sur trois ne sait pas où se faire dépister dans la commune">
          <span class="aide">Ce que l'on sait avant de commencer : le problème, en une phrase. Un constat général, jamais un cas.</span>
        </div>
        <div class="champ large">
          <label for="sources">Sources de ce constat</label>
          <input id="sources" v-model="fiche.sources_constat" maxlength="200" placeholder="Enquête de la mairie, 2025 ; entretiens avec deux centres de santé">
        </div>
        <div v-if="fiche.mode !== 'physique'" class="champ large">
          <label for="canaux">Canaux de diffusion</label>
          <input id="canaux" v-model="fiche.canaux" maxlength="400" placeholder="Facebook, WhatsApp, radio">
          <span class="aide">Séparés par des virgules.</span>
        </div>
      </div>
      <label class="case">
        <input v-model="fiche.relecture_clinique_requise" type="checkbox">
        <span>Les messages parlent de santé : un professionnel désigné les relit avant diffusion.</span>
      </label>
    </div>
    <div v-show="etape === 3" data-etape="3">
      <div class="grille-champs">
        <div class="champ large">
          <label for="structure">Structure qui porte ou demande la campagne</label>
          <select id="structure" v-model="fiche.structure_id">
            <option value="">Aucune (campagne de Yasal Santé)</option>
            <option v-for="s in structures" :key="s.id" :value="s.id">{{ s.nom }}</option>
          </select>
          <span class="aide">Avec une structure, son accord sur le périmètre est demandé avant le lancement. <NuxtLink to="/structures">Gérer les structures</NuxtLink></span>
        </div>
      </div>
      <label class="case">
        <input v-model="fiche.portail_partenaire" type="checkbox">
        <span>Ouvrir l'espace partenaire : les partenaires habilités voient les activités partagées et les totaux relus.</span>
      </label>
      <div v-if="fiche.portail_partenaire" class="champ">
        <label for="objectif-partenaire">Ce qui est attendu des partenaires</label>
        <input id="objectif-partenaire" v-model="fiche.objectif_partenaire" maxlength="200">
      </div>
      <label class="case">
        <input v-model="fiche.recrutement_ouvert" type="checkbox">
        <span>Ouvrir le recrutement des bénévoles : la campagne est proposée à qui demande un espace de bénévole, et elle a son lien d'inscription.</span>
      </label>
      <div class="champ fin-conservation">
        <label for="conservation">Fin de conservation des données nominatives</label>
        <ChampDate id="conservation" v-model="fiche.conservation_jusqu_au" :min="fiche.fin_le || undefined" />
        <span class="aide">Vide : 30 jours après la fin de la campagne. Passé cette date, plus aucune mission ni relevé ne s'écrit.</span>
      </div>
    </div>
    <div class="boutons">
      <button v-if="etape > 0" type="button" class="bouton bouton-discret" @click="aller(etape - 1)">Précédent</button>
      <button v-if="!derniere" type="button" class="bouton" @click="aller(etape + 1)">Suivant</button>
      <button type="submit" class="bouton" :class="{ 'bouton-secondaire': !derniere }" :disabled="envoi">{{ libelle }}</button>
      <slot />
    </div>
  </form>
</template>

<style scoped>
.fin-conservation { max-width: 420px; }
.reprise p { margin: 0 0 8px; }
.etapes { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(46%, 150px), 1fr)); gap: 6px; margin: 4px 0 16px; }
.etapes button { display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 8px 10px; border: 1px solid var(--bordure); border-radius: 10px; background: var(--surface); color: var(--texte); font: inherit; font-weight: 600; text-align: left; cursor: pointer; }
.etapes .actif { border-color: var(--primaire); background: var(--fond-doux); }
.rang { display: grid; place-items: center; flex: none; width: 24px; height: 24px; border-radius: 50%; border: 1px solid currentColor; font-size: 0.85rem; }
.actif .rang { background: var(--primaire); border-color: var(--primaire); color: #fff; }
</style>
