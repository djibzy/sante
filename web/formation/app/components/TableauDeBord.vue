<script setup lang="ts">
import type { ReglagesEquipe, TableauDeBord } from '~/types/formation'

// Ce qui attend l'équipe, puis qui travaille vraiment et ce qui bloque.
const { appeler } = useApiFormation()
const t = ref<TableauDeBord | null>(null)
const bot = ref<ReglagesEquipe['bot'] | null>(null)
onMounted(async () => {
  const [tableau, reglages] = await Promise.allSettled([
    appeler<TableauDeBord>('/api/v1/equipe/tableau'), appeler<ReglagesEquipe>('/api/v1/equipe/reglages'),
  ])
  if (tableau.status === 'fulfilled') t.value = tableau.value
  if (reglages.status === 'fulfilled') bot.value = reglages.value.bot
})
const botEnPanne = computed(() => bot.value && !(bot.value.regle && bot.value.joignable && bot.value.rappels_en_marche))
const attentes = computed(() => t.value
  ? [
      { n: t.value.demandes, nom: 'Inscriptions en attente' },
      { n: t.value.declarations, nom: 'Paiements à vérifier' },
      { n: t.value.a_relire, nom: 'Séries à relire' },
    ]
  : [])
const suivies = computed(() => t.value?.promotions.filter(p => p.acceptes) ?? [])
</script>

<template>
  <div>
    <p v-if="botEnPanne" class="alerte alerte-erreur">
      Les messages Telegram ne partent pas tous en ce moment. <NuxtLink to="/equipe/reglages">Voir ce qui manque</NuxtLink>
    </p>
    <template v-if="t">
      <dl class="carte bloc attentes">
        <div v-for="a in attentes" :key="a.nom"><dt>{{ a.nom }}</dt><dd>{{ a.n }}</dd></div>
      </dl>
      <details v-if="suivies.length || t.questions_difficiles.length" class="carte bloc">
        <summary>Qui travaille, et ce qui bloque</summary>
        <div v-if="suivies.length" class="tableau-defilant" tabindex="0" role="region" aria-label="Activité des promotions">
          <table class="tableau">
            <thead><tr><th scope="col">Promotion</th><th scope="col" class="nombre">Étudiants</th><th scope="col" class="nombre">Actifs (7 jours)</th><th scope="col" class="nombre">Revenus en 3e semaine</th></tr></thead>
            <tbody>
              <tr v-for="p in suivies" :key="p.promotion.id">
                <td><NuxtLink :to="`/equipe/promotions/${p.promotion.id}`">{{ nomPromotion(p.promotion) }}</NuxtLink></td>
                <td class="nombre">{{ p.acceptes }}</td><td class="nombre">{{ p.actifs }}</td>
                <td class="nombre">{{ p.concernes ? `${p.troisieme_semaine} sur ${p.concernes}` : 'Trop tôt' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="aide">La troisième semaine se compte à partir du premier exercice de chacun. C'est le chiffre qui dit si l'outil sert.</p>
        <template v-if="t.questions_difficiles.length">
          <h3>Questions ratées par plus de la moitié</h3>
          <p class="aide">Un point de cours à reprendre, ou une question mal posée : relisez-la.</p>
          <ul>
            <li v-for="q in t.questions_difficiles" :key="q.question_id">{{ q.enonce }} <span class="aide">{{ q.reussite }} % de réussite sur {{ q.reponses }} réponses · <NuxtLink :to="`/equipe/promotions/${q.promotion_id}`">{{ q.serie }}</NuxtLink></span></li>
          </ul>
        </template>
      </details>
    </template>
  </div>
</template>

<style scoped>
.attentes { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; margin-top: 0; }
dt { color: var(--texte-doux); font-size: 0.9rem; }
dd { margin: 0; font-family: var(--police-titres); font-size: 1.5rem; }
summary { cursor: pointer; font-weight: 650; }
.tableau-defilant { margin-top: 12px; }
li { margin-bottom: 8px; }
</style>
