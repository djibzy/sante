<script setup lang="ts">
import type { ProgressionEtudiant } from '~/types/formation'

useSeoMeta({ title: 'Progression de la promotion', robots: 'noindex' })
const id = useRoute().params.id as string
const { appeler, telecharger } = useApiFormation()
const chemin = `/api/v1/equipe/promotions/${id}/progression`
const lignes = ref<ProgressionEtudiant[]>([])
const { erreur, envoi, charge, agir, ouvrir } = useActions(async () => {
  lignes.value = await appeler<ProgressionEtudiant[]>(chemin)
})
const exporter = () => agir(() => telecharger(`${chemin}.csv`, 'progression.csv'))
const nombre = (n: number | null) => (n === null ? '–' : String(n).replace('.', ','))
</script>

<template>
  <section class="conteneur">
    <AccesCompte equipe @pret="ouvrir">
      <OngletsPromotion :id="id" />
      <div class="entete-page">
        <h1>Progression</h1>
        <button v-if="lignes.length" type="button" class="bouton bouton-secondaire" :disabled="envoi" @click="exporter">Télécharger pour Excel</button>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="charge && !lignes.length">Aucun étudiant accepté pour le moment.</p>
      <template v-if="lignes.length">
        <p class="aide">Moyennes sur 20. Un quiz compte une fois fermé.</p>
        <div class="carte tableau-defilant" tabindex="0" role="region" aria-label="Progression des étudiants">
          <table class="tableau">
            <thead>
              <tr>
                <th scope="col">Étudiant</th><th scope="col" class="nombre">Exercices</th><th scope="col" class="nombre">Quiz</th>
                <th scope="col" class="nombre">Moyenne quiz</th><th scope="col" class="nombre">Exposés</th>
                <th scope="col" class="nombre">Moyenne exposés</th><th scope="col" class="nombre">Questions retenues</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="l in lignes" :key="l.matricule">
                <th scope="row">{{ l.nom }}<br><span class="aide">{{ l.matricule }}</span></th>
                <td class="nombre">{{ l.exercices_faits }} / {{ l.exercices_total }}</td>
                <td class="nombre">{{ l.quiz_faits }} / {{ l.quiz_total }}</td>
                <td class="nombre">{{ nombre(l.moyenne_quiz) }}</td>
                <td class="nombre">{{ l.exposes_faits }}</td>
                <td class="nombre">{{ nombre(l.moyenne_exposes) }}</td>
                <td class="nombre">{{ l.questions_retenues }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </AccesCompte>
  </section>
</template>

<style scoped>
.carte { padding: 4px 12px; }
thead .nombre { white-space: normal; }
tbody th { font-weight: 650; min-width: 140px; }
tbody th .aide { font-weight: 400; white-space: nowrap; }
</style>
