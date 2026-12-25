<script setup lang="ts">
import type { FicheEquipe, QuestionReserve, QuestionSerie, SerieEquipe, TypeSerie } from '~/types/formation'

// Écrire ou reprendre un brouillon. Les heures sont celles de Bamako. Enregistrer remet la série
// à relire : une question changée n'a plus été vérifiée par personne. Tant qu'elle n'est pas
// enregistrée, la saisie est gardée dans ce navigateur : une page fermée par erreur ne perd rien.
const props = defineProps<{ promotion: string, serie: SerieEquipe | null, pack?: boolean }>()
const emit = defineEmits<{ enregistree: [], fermer: [] }>()
const { appeler } = useApiFormation()
const s = props.serie
const fiche = reactive({
  type: (s?.type ?? 'exercice') as TypeSerie,
  titre: s?.titre ?? '',
  consigne: s?.consigne ?? '',
  ouvre_le: versChamp(s?.ouvre_le ?? new Date().toISOString()),
  ferme_le: versChamp(s?.ferme_le ?? null),
  secondes_par_question: s?.secondes_par_question ?? 30,
  duree_minutes: s?.duree_minutes ?? 60,
  est_mensuelle: s?.est_mensuelle ?? false,
  est_libre: s?.est_libre ?? false,
})
// La clé suit la question quand on en ajoute ou en enlève ; la remarque est celle du relecteur.
interface Editee { cle: number, q: QuestionSerie, remarque: string }
let suivante = 0
const editer = (q?: Partial<QuestionSerie>, remarque = ''): Editee => ({ cle: suivante++, q: questionSerie(q), remarque })
const questions = ref<Editee[]>(s?.questions.map(q => editer(q, q.remarque)) ?? [editer()])
const themes = ref<string[]>([])
const fiches = ref<FicheEquipe[]>([])

const CLE = `formation-saisie:${s?.id ?? `nouvelle:${props.promotion}`}`
interface Saisie { le: string, fiche: typeof fiche, questions: { q: QuestionSerie, remarque: string }[] }
const contenu = () => JSON.stringify({ fiche, questions: questions.value.map(({ q, remarque }) => ({ q, remarque })) })
let depart = contenu()
const retrouvee = ref<Saisie | null>(null)
const abandon = ref(false)
let attente: ReturnType<typeof setTimeout> | undefined
function garder() {
  clearTimeout(attente)
  const actuel = contenu()
  if (actuel === depart) return
  try {
    localStorage.setItem(CLE, JSON.stringify({ le: new Date().toISOString(), ...JSON.parse(actuel) }))
  } catch { /* navigation privée ou mémoire pleine : la saisie reste à l'écran */ }
}
function oublier() {
  clearTimeout(attente)
  depart = contenu()
  try { localStorage.removeItem(CLE) } catch { /* rien n'était gardé */ }
}
function reprendre() {
  const gardee = retrouvee.value!
  Object.assign(fiche, gardee.fiche)
  questions.value = gardee.questions.map(({ q, remarque }) => editer(q, remarque))
  retrouvee.value = null
}
function fermer() {
  if (contenu() !== depart && !abandon.value) {
    abandon.value = true
    return
  }
  oublier()
  emit('fermer')
}
onMounted(async () => {
  try {
    const gardee = JSON.parse(localStorage.getItem(CLE) ?? 'null') as Saisie | null
    if (gardee?.fiche && Array.isArray(gardee.questions)) retrouvee.value = gardee
  } catch { /* saisie illisible : on repart de la série */ }
  watch([fiche, questions], () => {
    if (retrouvee.value) return // tant qu'on n'a pas choisi, l'ancienne saisie n'est pas remplacée
    clearTimeout(attente)
    attente = setTimeout(garder, 800)
  }, { deep: true })
  window.addEventListener('pagehide', garder)
  // Sans ces deux listes, on écrit quand même.
  const [desThemes, desFiches] = await Promise.allSettled([
    appeler<string[]>('/api/v1/equipe/themes'), appeler<FicheEquipe[]>(`/api/v1/equipe/promotions/${props.promotion}/fiches`),
  ])
  if (desThemes.status === 'fulfilled') themes.value = desThemes.value
  if (desFiches.status === 'fulfilled') fiches.value = desFiches.value
})
onBeforeUnmount(() => {
  window.removeEventListener('pagehide', garder)
  if (!retrouvee.value) garder()
})

/** Une étape de plus : même cas, même thème, juste après. */
function ajouterEtape(n: number) {
  const { cas, theme } = questions.value[n]!.q
  questions.value.splice(n + 1, 0, editer({ cas, theme }))
}
/** Une fiche de cours appartient à sa promotion : la question reprise ailleurs la laisse. */
function prendre(reprise: QuestionReserve) {
  const ici = reprise.promotion.id === props.promotion
  const ecrites = questions.value.filter(({ q }) => q.enonce.trim() || q.choix.some(c => c.trim()))
  questions.value = [...ecrites, editer({ ...reprise, fiche_id: ici ? reprise.fiche_id : null })]
}

const erreur = ref('')
const envoi = ref(false)

const REGLES: Record<TypeSerie, string> = {
  exercice: 'Sans limite de temps, corrigé à chaque question, à refaire autant qu\'on veut.',
  quiz: 'Temps compté, un seul essai, correction après la fermeture.',
  examen: 'Toutes les questions ensemble, une durée pour le tout.',
}

function probleme(liste: QuestionSerie[]): string {
  for (const [n, q] of liste.entries()) {
    const manque = problemeQuestion(q)
    if (manque) return `Question ${n + 1} : ${manque}`
  }
  if (fiche.ferme_le && fiche.ferme_le <= fiche.ouvre_le) return 'La fermeture doit venir après l\'ouverture.'
  return ''
}

/** Les questions d'un tableau s'ajoutent à celles déjà écrites ; une question vide leur cède. */
const importees = ref('')
const refusees = ref<string[]>([])
async function importer(evenement: Event) {
  const champ = evenement.target as HTMLInputElement
  const fichier = champ.files?.[0]
  if (!fichier) return
  importees.value = ''
  const { questions: lues, problemes } = lireQuestions(await lireFichierTexte(fichier))
  champ.value = '' // le même fichier, corrigé, peut être repris
  const ecrites = questions.value.filter(({ q }) => q.enonce.trim() || q.choix.some(c => c.trim()))
  const place = 100 - ecrites.length
  refusees.value = lues.length > place ? [...problemes, 'Une série compte 100 questions au plus : la suite n\'a pas été prise.'] : problemes
  const prises = lues.slice(0, place)
  if (!prises.length) return
  questions.value = [...ecrites, ...prises.map(q => editer(q))]
  importees.value = `${prises.length} question${prises.length > 1 ? 's ajoutées' : ' ajoutée'}. Relisez-les avant d'enregistrer.`
}

async function enregistrer() {
  const liste = questions.value.map(({ q }) => nettoyerQuestion(q))
  erreur.value = probleme(liste)
  if (!erreur.value) {
    envoi.value = true
    const body = {
      ...fiche, ouvre_le: depuisChamp(fiche.ouvre_le), ferme_le: depuisChamp(fiche.ferme_le),
      secondes_par_question: fiche.type === 'quiz' ? fiche.secondes_par_question : null,
      duree_minutes: fiche.type === 'examen' ? fiche.duree_minutes : null, questions: liste,
    }
    try {
      if (s) await appeler(`/api/v1/equipe/series/${s.id}`, { method: 'PUT', body })
      else await appeler(`/api/v1/equipe/promotions/${props.promotion}/series`, { method: 'POST', body })
      oublier()
      emit('enregistree')
    } catch (e) {
      erreur.value = messageErreur(e)
    } finally {
      envoi.value = false
    }
  }
  if (erreur.value) {
    await nextTick()
    document.getElementById('erreur-serie')?.focus()
  }
}
</script>

<template>
  <form @submit.prevent="enregistrer">
    <div v-if="retrouvee" class="alerte alerte-info" role="status">
      <p>Une saisie du {{ formaterDateHeure(retrouvee.le) }} n'a pas été enregistrée ({{ compter(retrouvee.questions.length, 'question') }}).</p>
      <div class="boutons">
        <button type="button" class="bouton" @click="reprendre">La reprendre</button>
        <button type="button" class="bouton bouton-discret" @click="retrouvee = null; oublier()">L'oublier</button>
      </div>
    </div>
    <div class="carte bloc">
      <h2>{{ s ? 'Modifier la série' : 'Nouvelle série' }}</h2>
      <div class="grille-champs">
        <div class="champ">
          <label for="type">Type</label>
          <select id="type" v-model="fiche.type"><option value="exercice">Exercice</option><option value="quiz">Quiz</option><option value="examen">Examen blanc</option></select>
        </div>
        <div class="champ"><label for="titre">Titre</label><input id="titre" v-model="fiche.titre" required minlength="3" maxlength="160"></div>
        <div class="champ"><label for="ouvre">Ouverture</label><input id="ouvre" v-model="fiche.ouvre_le" type="datetime-local" required></div>
        <div class="champ"><label for="ferme">Fermeture{{ fiche.type === 'quiz' ? '' : ' (facultatif)' }}</label><input id="ferme" v-model="fiche.ferme_le" type="datetime-local" :required="fiche.type === 'quiz'"></div>
        <div v-if="fiche.type === 'quiz'" class="champ"><label for="temps">Secondes par question</label><input id="temps" v-model.number="fiche.secondes_par_question" type="number" min="10" max="600" required></div>
        <div v-if="fiche.type === 'examen'" class="champ"><label for="duree">Durée de l'examen (minutes)</label><input id="duree" v-model.number="fiche.duree_minutes" type="number" min="5" max="300" required></div>
      </div>
      <p class="aide">
        {{ REGLES[fiche.type] }}
        <template v-if="fiche.type === 'examen'">{{ fiche.ferme_le ? 'Avec une fermeture : un seul essai, correction pour tous à la fermeture.' : 'Sans fermeture : chacun le passe quand il veut, voit sa correction en rendant sa copie, et peut le refaire.' }}</template>
        Heures de Bamako.
      </p>
      <div class="champ"><label for="consigne">Consigne (facultatif)</label><textarea id="consigne" v-model="fiche.consigne" rows="2" maxlength="1000" /></div>
      <label class="case"><input v-model="fiche.est_mensuelle" type="checkbox"> <span>Grand exercice du mois<br><span class="aide">Mis en avant dans l'espace des étudiants et annoncé comme tel.</span></span></label>
      <label v-if="pack" class="case"><input v-model="fiche.est_libre" type="checkbox"> <span>Extrait gratuit<br><span class="aide">Ouvert à qui n'a pas encore payé le pack, pour l'essayer.</span></span></label>
      <div class="champ">
        <label for="import">Ajouter des questions depuis un tableau (fichier CSV, facultatif)</label>
        <input id="import" type="file" accept=".csv,text/csv,text/plain" @change="importer">
        <span class="aide"><a href="/modele-questions.csv" download>Télécharger le modèle</a>, à remplir dans Excel ou Google Sheets puis à enregistrer au format CSV.</span>
      </div>
      <div v-if="importees" class="alerte alerte-succes" role="status">{{ importees }}</div>
      <div v-if="refusees.length" class="alerte alerte-erreur" role="alert">
        Lignes à corriger dans le tableau :
        <ul class="refusees"><li v-for="r in refusees" :key="r">{{ r }}</li></ul>
      </div>
    </div>

    <ReserveQuestions :themes="themes" :complet="questions.length >= 100" @prendre="prendre" />

    <fieldset v-for="({ q, cle, remarque }, n) in questions" :key="cle" class="carte bloc">
      <legend class="visuellement-cache">Question {{ n + 1 }}</legend>
      <div class="entete-page">
        <h3 aria-hidden="true">Question {{ n + 1 }}</h3>
        <button v-if="questions.length > 1" type="button" class="bouton bouton-discret danger" :aria-label="`Enlever la question ${n + 1}`" @click="questions.splice(n, 1)">Enlever</button>
      </div>
      <p v-if="remarque" class="alerte alerte-erreur">Remarque du relecteur : {{ remarque }}</p>
      <ChampsQuestion :model-value="q" :n="n" />
      <ComplementsQuestion :model-value="q" :n="n" :themes="themes" :fiches="fiches" @etape="ajouterEtape(n)" />
    </fieldset>

    <div v-if="erreur" id="erreur-serie" class="alerte alerte-erreur" role="alert" tabindex="-1">{{ erreur }}</div>
    <div v-if="abandon" class="alerte alerte-erreur" role="alert">
      <p>Ce que vous venez d'écrire sera perdu. Fermer quand même ?</p>
      <div class="boutons">
        <button type="button" class="bouton" @click="fermer">Oui, tout abandonner</button>
        <button type="button" class="bouton bouton-discret" @click="abandon = false">Continuer à écrire</button>
      </div>
    </div>
    <div v-else class="boutons">
      <button type="button" class="bouton bouton-secondaire" :disabled="questions.length >= 100" @click="questions.push(editer())">Ajouter une question</button>
      <button type="submit" class="bouton" :disabled="envoi">Enregistrer le brouillon</button>
      <button type="button" class="bouton bouton-discret" @click="fermer">Fermer sans enregistrer</button>
    </div>
  </form>
</template>

<style scoped>
fieldset { min-width: 0; margin-inline: 0; }
h3 { margin: 0; }
.refusees { margin: 0; padding-left: 1.2em; }
</style>
