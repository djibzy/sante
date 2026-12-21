<script setup lang="ts">
import type { QuestionSaisie, SerieEquipe, TypeSerie } from '~/types/formation'

// Écrire ou reprendre un brouillon. Les heures sont celles de Bamako. Enregistrer remet la série
// à relire : une question changée n'a plus été vérifiée par personne.
const props = defineProps<{ promotion: string, serie: SerieEquipe | null }>()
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
})
const vierge = (): QuestionSaisie => ({ enonce: '', choix: ['', '', '', ''], bonnes: [], explication: '' })
const questions = ref<QuestionSaisie[]>(s?.questions.map(q => ({
  enonce: q.enonce, choix: [...q.choix], bonnes: [...q.bonnes], explication: q.explication,
})) ?? [vierge()])
const erreur = ref('')
const envoi = ref(false)

function basculer(q: QuestionSaisie, i: number) {
  q.bonnes = q.bonnes.includes(i) ? q.bonnes.filter(b => b !== i) : [...q.bonnes, i]
}

/** Les choix laissés vides ne partent pas ; les bonnes réponses suivent le nouveau rang. */
function nettoyer(q: QuestionSaisie): QuestionSaisie {
  const gardes = q.choix.map((texte, i) => ({ texte: texte.trim(), i })).filter(c => c.texte)
  return {
    enonce: q.enonce, explication: q.explication,
    choix: gardes.map(c => c.texte),
    bonnes: gardes.flatMap((c, rang) => (q.bonnes.includes(c.i) ? [rang] : [])),
  }
}

function probleme(liste: QuestionSaisie[]): string {
  for (const [n, q] of liste.entries()) {
    if (q.choix.length < 2) return `Question ${n + 1} : écrivez au moins deux choix.`
    if (new Set(q.choix).size !== q.choix.length) return `Question ${n + 1} : deux choix sont identiques.`
    if (!q.bonnes.length) return `Question ${n + 1} : cochez la bonne réponse.`
  }
  if (fiche.ferme_le && fiche.ferme_le <= fiche.ouvre_le) return 'La fermeture doit venir après l\'ouverture.'
  return ''
}

async function enregistrer() {
  const liste = questions.value.map(nettoyer)
  erreur.value = probleme(liste)
  if (!erreur.value) {
    envoi.value = true
    const body = {
      ...fiche, ouvre_le: depuisChamp(fiche.ouvre_le), ferme_le: depuisChamp(fiche.ferme_le),
      secondes_par_question: fiche.type === 'quiz' ? fiche.secondes_par_question : null, questions: liste,
    }
    try {
      if (s) await appeler(`/api/v1/equipe/series/${s.id}`, { method: 'PUT', body })
      else await appeler(`/api/v1/equipe/promotions/${props.promotion}/series`, { method: 'POST', body })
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
    <div class="carte bloc">
      <h2>{{ s ? 'Modifier la série' : 'Nouvelle série' }}</h2>
      <div class="grille-champs">
        <div class="champ">
          <label for="type">Type</label>
          <select id="type" v-model="fiche.type"><option value="exercice">Exercice</option><option value="quiz">Quiz</option></select>
        </div>
        <div class="champ"><label for="titre">Titre</label><input id="titre" v-model="fiche.titre" required minlength="3" maxlength="160"></div>
        <div class="champ"><label for="ouvre">Ouverture</label><input id="ouvre" v-model="fiche.ouvre_le" type="datetime-local" required></div>
        <div class="champ"><label for="ferme">Fermeture{{ fiche.type === 'quiz' ? '' : ' (facultatif)' }}</label><input id="ferme" v-model="fiche.ferme_le" type="datetime-local" :required="fiche.type === 'quiz'"></div>
        <div v-if="fiche.type === 'quiz'" class="champ"><label for="temps">Secondes par question</label><input id="temps" v-model.number="fiche.secondes_par_question" type="number" min="10" max="600" required></div>
      </div>
      <p class="aide">
        {{ fiche.type === 'quiz' ? 'Temps compté, un seul essai, correction après la fermeture.' : 'Sans limite de temps, corrigé à chaque question, à refaire autant qu\'on veut.' }}
        Heures de Bamako.
      </p>
      <div class="champ"><label for="consigne">Consigne (facultatif)</label><textarea id="consigne" v-model="fiche.consigne" rows="2" maxlength="1000" /></div>
    </div>

    <fieldset v-for="(q, n) in questions" :key="n" class="carte bloc">
      <legend class="visuellement-cache">Question {{ n + 1 }}</legend>
      <div class="entete-page">
        <h3 aria-hidden="true">Question {{ n + 1 }}</h3>
        <button v-if="questions.length > 1" type="button" class="bouton bouton-discret danger" :aria-label="`Enlever la question ${n + 1}`" @click="questions.splice(n, 1)">Enlever</button>
      </div>
      <div class="champ"><label :for="`enonce-${n}`">Question</label><textarea :id="`enonce-${n}`" v-model="q.enonce" rows="2" required minlength="5" maxlength="1000" /></div>
      <p class="aide">Écrivez les choix, puis cochez la ou les bonnes réponses.</p>
      <div v-for="(_, i) in q.choix" :key="i" class="choix">
        <input type="checkbox" :checked="q.bonnes.includes(i)" :aria-label="`Question ${n + 1}, choix ${i + 1} : bonne réponse`" @change="basculer(q, i)">
        <input v-model="q.choix[i]" type="text" maxlength="300" :aria-label="`Question ${n + 1}, choix ${i + 1}`" :placeholder="`Choix ${i + 1}`">
      </div>
      <button v-if="q.choix.length < 6" type="button" class="bouton bouton-discret" @click="q.choix.push('')">Ajouter un choix</button>
      <div class="champ"><label :for="`explication-${n}`">Explication montrée à la correction</label><textarea :id="`explication-${n}`" v-model="q.explication" rows="2" maxlength="1000" /></div>
    </fieldset>

    <div v-if="erreur" id="erreur-serie" class="alerte alerte-erreur" role="alert" tabindex="-1">{{ erreur }}</div>
    <div class="boutons">
      <button type="button" class="bouton bouton-secondaire" :disabled="questions.length >= 100" @click="questions.push(vierge())">Ajouter une question</button>
      <button type="submit" class="bouton" :disabled="envoi">Enregistrer le brouillon</button>
      <button type="button" class="bouton bouton-discret" @click="emit('fermer')">Fermer sans enregistrer</button>
    </div>
  </form>
</template>

<style scoped>
fieldset { min-width: 0; margin-inline: 0; }
h3 { margin: 0; }
.choix { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
.choix input[type='checkbox'] { width: 24px; height: 24px; flex-shrink: 0; margin: 0; accent-color: var(--primaire); }
.choix input[type='text'] { flex: 1; min-width: 0; min-height: 46px; padding: 0 0.9em; border: 1.5px solid var(--bordure); border-radius: 10px; font: inherit; color: inherit; background: var(--surface); }
</style>
