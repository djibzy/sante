<script setup lang="ts">
import { AGES, CORPULENCES, NIVEAUX, PARTIR_SI, URGENCES, ZONES } from '~/utils/symptomes-contenu'
import type { Age, Corpulence, Grossesse, Sexe, Symptome, Zone } from '~/utils/symptomes-contenu'
import type { Orientation, Profil } from '~/utils/symptomes'

// Le guide des symptômes. Les réponses vivent dans cette page et nulle part ailleurs : ni adresse,
// ni stockage du téléphone, ni envoi au serveur. Fermer ou recharger la page les efface.
definePageMeta({ middleware: 'guide-symptomes' })
const { relu } = useGuideSymptomes()
useSeoMeta({
  title: 'Quel soin chercher ?',
  description: 'Montrez où cela fait mal, répondez à quelques questions, et voyez quel soin chercher à Bamako.',
  robots: relu ? undefined : 'noindex',
})

type Etape = 'profil' | 'dangers' | 'corps' | 'symptome' | 'details' | 'reponse'
const ORDRE: Etape[] = ['profil', 'dangers', 'corps', 'symptome', 'details']
const etape = ref<Etape>('profil')
const parcourues = ref<Etape[]>([])
const age = ref<Age | ''>('')
const sexe = ref<Sexe | ''>('')
const grossesse = ref<Grossesse | ''>('')
const corpulence = ref<Corpulence | ''>('')
const coches = ref<string[]>([])
const zone = ref<Zone>('partout')
const symptome = ref<Symptome | null>(null)
const force = ref<'supportable' | 'forte' | ''>('')
const reponse = ref<Orientation | null>(null)
const titre = ref<HTMLElement | null>(null)

const demanderGrossesse = computed(() => sexe.value === 'femme' && (age.value === 'ado' || age.value === 'adulte'))
const profilPret = computed(() => !!age.value && !!sexe.value && !!corpulence.value && (!demanderGrossesse.value || !!grossesse.value))
const profil = computed<Profil>(() => ({
  age: age.value || 'adulte', sexe: sexe.value || 'femme', grossesse: demanderGrossesse.value ? grossesse.value || 'peut-etre' : 'non',
  corpulence: corpulence.value || 'moyenne',
}))
const signes = computed(() => (symptome.value ? signesPour(profil.value, symptome.value) : []))

async function montrer(suivante: Etape) {
  etape.value = suivante
  await nextTick()
  window.scrollTo({ top: 0 })
  titre.value?.focus({ preventScroll: true })
}
function avancer(suivante: Etape) {
  parcourues.value.push(etape.value)
  return montrer(suivante)
}
function reculer() {
  coches.value = []
  reponse.value = null
  return montrer(parcourues.value.pop() ?? 'profil')
}
function recommencer() {
  age.value = sexe.value = corpulence.value = grossesse.value = force.value = ''
  coches.value = []
  symptome.value = reponse.value = null
  parcourues.value = []
  return montrer('profil')
}
function apresDangers(liste: string[]) {
  if (liste.length) {
    symptome.value = null
    reponse.value = orienterDanger(liste)
    return avancer('reponse')
  }
  return avancer('corps')
}
function choisirZone(choix: Zone) {
  zone.value = choix
  return avancer('symptome')
}
function choisirSymptome(choix: Symptome) {
  symptome.value = choix
  coches.value = []
  force.value = ''
  // Déjà une urgence : aucune question de plus.
  if (choix.base === 'urgence') {
    reponse.value = orienter(profil.value, choix, [], false)
    return avancer('reponse')
  }
  return avancer('details')
}
function repondre() {
  reponse.value = orienter(profil.value, symptome.value!, coches.value, force.value === 'forte')
  return avancer('reponse')
}
</script>

<template>
  <div class="conteneur guide">
    <p v-if="!relu" class="alerte alerte-erreur" role="note"><strong>Essai, pas encore relu par un soignant.</strong> Ne suivez pas ces réponses pour une vraie personne.</p>
    <p v-if="etape !== 'reponse'" class="avance">
      Étape {{ ORDRE.indexOf(etape) + 1 }} sur {{ ORDRE.length }}
      <button v-if="parcourues.length" type="button" class="lien" @click="reculer">Retour</button>
    </p>

    <form v-if="etape === 'profil'" @submit.prevent="avancer('dangers')">
      <h1 ref="titre" tabindex="-1">Quel soin chercher ?</h1>
      <p class="intro">Montrez où cela fait mal, répondez à quelques questions, et voyez où aller. Vos réponses restent dans votre téléphone : rien n'est enregistré.</p>
      <p class="secours">Urgence ? Appelez le <a :href="`tel:${URGENCES[0]!.numero}`">{{ URGENCES[0]!.numero }}</a> ({{ URGENCES[0]!.nom }}).</p>
      <fieldset>
        <legend>Âge de la personne malade</legend>
        <label v-for="a in AGES" :key="a.code" class="option"><input v-model="age" type="radio" name="age" :value="a.code">{{ a.nom }}</label>
      </fieldset>
      <fieldset>
        <legend>C'est</legend>
        <label class="option"><input v-model="sexe" type="radio" name="sexe" value="femme">Une femme, une fille</label>
        <label class="option"><input v-model="sexe" type="radio" name="sexe" value="homme">Un homme, un garçon</label>
      </fieldset>
      <fieldset v-if="demanderGrossesse">
        <legend>Est-elle enceinte ?</legend>
        <label class="option"><input v-model="grossesse" type="radio" name="grossesse" value="oui">Oui</label>
        <label class="option"><input v-model="grossesse" type="radio" name="grossesse" value="non">Non</label>
        <label class="option"><input v-model="grossesse" type="radio" name="grossesse" value="peut-etre">Peut-être</label>
      </fieldset>
      <fieldset v-if="age && sexe" class="corpulences" :class="{ images: intimeSurLeCorps(profil) }">
        <legend>Le corps le plus proche</legend>
        <label v-for="c in CORPULENCES" :key="c.code" class="option">
          <img v-if="intimeSurLeCorps(profil)" :src="`/corps/${sexe}${c.code === 'moyenne' ? '' : `-${c.code}`}.webp`" alt="" width="600" height="1200">
          <input v-model="corpulence" type="radio" name="corpulence" :value="c.code">
          <span>{{ c.nom }}<small v-if="c.aide">{{ c.aide }}</small></span>
        </label>
      </fieldset>
      <button type="submit" class="bouton" :disabled="!profilPret">Continuer</button>
      <p class="aide">Ce guide oriente vers un soin. Il ne dit pas quelle maladie vous avez et ne remplace pas un soignant.</p>
    </form>

    <form v-else-if="etape === 'dangers'" @submit.prevent="apresDangers(coches)">
      <h1 ref="titre" tabindex="-1">Y a-t-il un de ces signes ?</h1>
      <p class="intro">Cochez tout ce qui est vrai maintenant.</p>
      <div class="cases">
        <label v-for="d in dangersPour(profil)" :key="d.texte" class="option"><input v-model="coches" type="checkbox" :value="d.texte">{{ d.texte }}</label>
      </div>
      <button v-if="coches.length" type="submit" class="bouton bouton-danger">Voir quoi faire</button>
      <button v-else type="submit" class="bouton">Aucun de ces signes</button>
    </form>

    <div v-else-if="etape === 'corps'">
      <h1 ref="titre" tabindex="-1">Où est le problème ?</h1>
      <p class="intro">Touchez l'endroit sur le corps, ou choisissez dans la liste.</p>
      <div class="deux">
        <CorpsAToucher :sexe="profil.sexe" :corpulence="profil.corpulence" :intime="intimeSurLeCorps(profil)" @choisir="choisirZone" />
        <ul class="choix">
          <li v-for="z in ZONES" :key="z.code"><button type="button" @click="choisirZone(z.code)">{{ nomZone(z.code, profil) }}</button></li>
        </ul>
      </div>
    </div>

    <div v-else-if="etape === 'symptome'">
      <h1 ref="titre" tabindex="-1">Qu'est-ce qui gêne le plus ?</h1>
      <p class="intro">{{ nomZone(zone, profil) }}</p>
      <ul class="choix">
        <li v-for="s in symptomesPour(profil, zone)" :key="s.code"><button type="button" @click="choisirSymptome(s)">{{ s.nom }}</button></li>
      </ul>
    </div>

    <form v-else-if="etape === 'details' && symptome" @submit.prevent="repondre">
      <h1 ref="titre" tabindex="-1">{{ symptome.nom }}</h1>
      <template v-if="signes.length">
        <p class="intro">Cochez ce qui est vrai. Rien de tout cela ? Passez à la suite.</p>
        <div class="cases">
          <label v-for="s in signes" :key="s.texte" class="option"><input v-model="coches" type="checkbox" :value="s.texte">{{ s.texte }}</label>
        </div>
      </template>
      <fieldset>
        <legend>La douleur ou la gêne est</legend>
        <label class="option"><input v-model="force" type="radio" name="force" value="supportable">Supportable</label>
        <label class="option"><input v-model="force" type="radio" name="force" value="forte">Très forte</label>
      </fieldset>
      <button type="submit" class="bouton" :disabled="!force">Voir la réponse</button>
    </form>

    <div v-else-if="etape === 'reponse' && reponse">
      <section class="reponse" :class="`niveau-${reponse.niveau}`">
        <h1 ref="titre" tabindex="-1">{{ NIVEAUX[reponse.niveau].titre }}</h1>
        <p>{{ NIVEAUX[reponse.niveau].texte }}</p>
        <p v-if="reponse.niveau === 'urgence'" class="numeros">
          <a v-for="u in URGENCES" :key="u.numero" :href="`tel:${u.numero}`" class="bouton">{{ u.nom }} : {{ u.numero }}</a>
        </p>
      </section>
      <p v-if="symptome?.conseil" class="conseil"><strong>Conseil :</strong> {{ symptome.conseil }}</p>
      <p v-if="symptome && conseilCorpulence(profil)" class="conseil"><strong>Poids :</strong> {{ conseilCorpulence(profil) }}</p>
      <template v-if="reponse.niveau !== 'urgence'">
        <h2>Partez aux urgences si</h2>
        <ul class="partir"><li v-for="p in PARTIR_SI" :key="p">{{ p }}</li></ul>
      </template>
      <CentresPourSoin :services="reponse.services" :urgence="reponse.niveau === 'urgence'" />
      <h2>À dire au soignant</h2>
      <ul class="partir"><li v-for="r in reponse.raisons" :key="r">{{ r }}</li></ul>
      <p class="aide">Ce guide ne dit pas quelle maladie vous avez et ne remplace pas un soignant.<template v-if="relu"> Contenu relu par {{ relu.nom }}, {{ relu.metier }}, le {{ formaterDate(relu.le) }}.</template></p>
      <p class="fin">
        <button type="button" class="bouton bouton-secondaire" @click="recommencer">Recommencer</button>
        <button type="button" class="lien" @click="reculer">Changer mes réponses</button>
      </p>
    </div>
  </div>
</template>

<style scoped>
.guide { max-width: 820px; padding-block: 24px 56px; }
h1 { margin: 6px 0 0; font-size: clamp(1.9rem, 5vw, 2.6rem); line-height: 1.1; text-wrap: balance; }
h1:focus { outline: none; }
h2 { margin: 28px 0 8px; font-size: 1.4rem; }
.intro { max-width: 38em; margin: 10px 0 18px; color: var(--texte-doux); font-size: 1.08rem; }
.avance { display: flex; justify-content: space-between; align-items: center; min-height: 44px; margin: 0; color: var(--texte-doux); font-weight: 650; }
.lien { min-height: 44px; padding: 0 8px; border: 0; background: none; color: var(--primaire); font: inherit; font-weight: 700; text-decoration: underline; cursor: pointer; }
.secours { margin: 0 0 20px; padding: 12px 16px; border-radius: 12px; background: var(--sable); font-weight: 650; }
.secours a { color: var(--accent-texte); font-size: 1.15em; }
fieldset { min-width: 0; margin: 0 0 22px; padding: 0; border: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 210px), 1fr)); gap: 8px; }
legend { margin-bottom: 8px; padding: 0; font-weight: 700; font-size: 1.1rem; }
.cases { display: grid; gap: 8px; margin-bottom: 22px; }
.option { display: flex; align-items: center; gap: 12px; min-height: 52px; margin: 0; padding: 8px 14px; border: 1.5px solid #d8ccb8; border-radius: 12px; background: #fff; font-weight: 600; cursor: pointer; }
.option:has(:checked) { border-color: var(--primaire); background: var(--primaire-clair); }
.option input { width: 22px; height: 22px; flex-shrink: 0; margin: 0; accent-color: var(--primaire); }
.option small { display: block; color: var(--texte-doux); font-weight: 500; font-size: .92rem; }
.images { grid-template-columns: repeat(5, minmax(0, 1fr)); }
.images .option { flex-direction: column; gap: 6px; padding: 6px 6px 12px; text-align: center; line-height: 1.2; }
.images img { width: 100%; height: auto; border-radius: 8px; }
.bouton { min-height: 52px; }
.bouton-danger { background: var(--danger); color: #fff; }
.deux { display: grid; grid-template-columns: minmax(0, 340px) minmax(0, 1fr); gap: 28px; align-items: start; }
.choix { display: grid; gap: 8px; margin: 0; padding: 0; list-style: none; }
.choix button { width: 100%; min-height: 54px; padding: 8px 16px; border: 1.5px solid #d8ccb8; border-radius: 12px; background: #fff; color: var(--texte); font: inherit; font-weight: 650; text-align: left; cursor: pointer; }
.choix button:hover { border-color: var(--primaire); }
.reponse { padding: 22px; border-radius: 18px; color: #fff; }
.reponse p { margin: 10px 0 0; font-size: 1.08rem; }
.niveau-urgence { background: #9e1428; }
.niveau-jour { background: #7a4b12; }
.niveau-semaine { background: var(--vert-nuit); }
.numeros { display: flex; flex-wrap: wrap; gap: 10px; }
.numeros .bouton { background: #fff; color: #9e1428; font-weight: 750; }
.conseil { margin: 18px 0 0; padding: 14px 18px; border-radius: 12px; background: var(--sable); }
.partir { margin: 0; padding-left: 1.2em; }
.aide { margin-top: 20px; }
.fin { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
@media (max-width: 700px) {
  .images { gap: 4px; }
  .images .option { padding: 4px 2px 10px; font-size: .84rem; }
  .images small { display: none; }
  .deux { grid-template-columns: minmax(0, 1fr); } }
</style>
