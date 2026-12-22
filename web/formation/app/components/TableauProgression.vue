<script setup lang="ts">
import type { ProgressionEtudiant } from '~/types/formation'

// La progression d'une classe ou d'un pack : la même pour l'équipe et pour l'école abonnée.
defineProps<{ lignes: ProgressionEtudiant[] }>()
const nombre = (n: number | null) => (n === null ? '–' : String(n).replace('.', ','))
</script>

<template>
  <div>
    <p class="aide">Moyennes sur 20. Un quiz compte une fois fermé ; un examen blanc, avec sa meilleure note.</p>
    <div class="carte tableau-defilant" tabindex="0" role="region" aria-label="Progression des étudiants">
      <table class="tableau">
        <thead>
          <tr>
            <th scope="col">Étudiant</th><th scope="col" class="nombre">Exercices</th><th scope="col" class="nombre">Quiz</th>
            <th scope="col" class="nombre">Moyenne quiz</th><th scope="col" class="nombre">Examens blancs</th>
            <th scope="col" class="nombre">Moyenne examens</th><th scope="col" class="nombre">Exposés</th>
            <th scope="col" class="nombre">Moyenne exposés</th><th scope="col" class="nombre">Questions retenues</th>
            <th scope="col" class="nombre">Staffs suivis</th><th scope="col" class="nombre">Moyenne staffs</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="l in lignes" :key="l.matricule">
            <th scope="row">{{ l.nom }}<br><span class="aide">{{ l.matricule }}</span></th>
            <td class="nombre">{{ l.exercices_faits }} / {{ l.exercices_total }}</td>
            <td class="nombre">{{ l.quiz_faits }} / {{ l.quiz_total }}</td>
            <td class="nombre">{{ nombre(l.moyenne_quiz) }}</td>
            <td class="nombre">{{ l.examens_faits }} / {{ l.examens_total }}</td>
            <td class="nombre">{{ nombre(l.moyenne_examens) }}</td>
            <td class="nombre">{{ l.exposes_faits }}</td>
            <td class="nombre">{{ nombre(l.moyenne_exposes) }}</td>
            <td class="nombre">{{ l.questions_retenues }}</td>
            <td class="nombre">{{ l.staffs_suivis }} / {{ l.staffs_total }}</td>
            <td class="nombre">{{ nombre(l.moyenne_staffs) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.carte { padding: 4px 12px; }
thead .nombre { white-space: normal; }
tbody th { font-weight: 650; min-width: 140px; }
tbody th .aide { font-weight: 400; white-space: nowrap; }
</style>
