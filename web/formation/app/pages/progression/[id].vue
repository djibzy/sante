<script setup lang="ts">
import type { Progression } from '~/types/formation'

useSeoMeta({ title: 'Ma progression', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler } = useApiFormation()
const p = ref<Progression | null>(null)
const { erreur, ouvrir } = useActions(async () => {
  p.value = await appeler<Progression>(`/api/v1/promotions/${id}/progression`)
})
const lignes = computed(() => p.value && [
  { nom: 'Exercices terminés', faits: p.value.exercices_faits, total: p.value.exercices_total },
  { nom: 'Quiz passés', faits: p.value.quiz_faits, total: p.value.quiz_total },
  { nom: 'Examens blancs passés', faits: p.value.examens_faits, total: p.value.examens_total },
  ...(p.value.staffs_total ? [{ nom: 'Staffs suivis', faits: p.value.staffs_suivis, total: p.value.staffs_total }] : []),
])
</script>

<template>
  <section class="conteneur etroit">
    <AccesCompte @pret="ouvrir">
      <h1>Ma progression</h1>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-else-if="!p" class="aide" role="status">Chargement…</p>
      <template v-else>
        <div class="carte bloc">
          <div v-for="l in lignes" :key="l.nom" class="barre">
            <p><span>{{ l.nom }}</span><strong>{{ l.faits }} sur {{ l.total }}</strong></p>
            <progress :value="l.faits" :max="l.total || 1" :aria-label="l.nom" />
          </div>
          <p class="aide">Un quiz compte ici une fois fermé. Pour un examen blanc refait, c'est la meilleure note.</p>
        </div>
        <dl class="carte bloc notes">
          <div><dt>Moyenne des quiz</dt><dd>{{ surVingt(p.moyenne_quiz) }}</dd></div>
          <div><dt>Moyenne des examens blancs</dt><dd>{{ surVingt(p.moyenne_examens) }}</dd></div>
          <div><dt>Moyenne des exposés</dt><dd>{{ surVingt(p.moyenne_exposes) }}</dd></div>
          <div v-if="p.moyenne_staffs !== null"><dt>Exercices des staffs</dt><dd>{{ surVingt(p.moyenne_staffs) }}</dd></div>
          <div><dt>Exposés présentés</dt><dd>{{ p.exposes_faits }}</dd></div>
          <div><dt>Questions retenues</dt><dd>{{ p.questions_retenues }}</dd></div>
        </dl>
        <p class="aide">Vous et l'équipe voyez cette page, ainsi que la personne désignée par votre école si elle est abonnée.</p>
      </template>
      <p><NuxtLink to="/espace">Retour à mon espace</NuxtLink></p>
    </AccesCompte>
  </section>
</template>

<style scoped>
.barre { margin-bottom: 16px; }
.barre p { display: flex; justify-content: space-between; gap: 12px; margin: 0 0 6px; }
progress { width: 100%; height: 12px; border: 0; border-radius: 6px; overflow: hidden; background: var(--sable); appearance: none; }
progress::-webkit-progress-bar { background: var(--sable); }
progress::-webkit-progress-value { background: var(--primaire); }
progress::-moz-progress-bar { background: var(--primaire); }
.notes { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 16px; margin-top: 0; }
dt { color: var(--texte-doux); font-size: 0.9rem; }
dd { margin: 0; font-family: var(--police-titres); font-size: 1.3rem; }
</style>
