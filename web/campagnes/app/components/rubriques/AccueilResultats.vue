<script setup lang="ts">
import type { Bilan, Moyens, StatistiquesChaine } from '~/types/campagnes'

// Résultats : quatre grands chiffres, le rapport en un bouton, puis le détail pour qui le veut.
// Un responsable des bénévoles n'a que les indicateurs, comme avant (l'API vérifie).
const { reference, campagne, chargerCampagne } = useCampagne()
useSeoMeta({ title: 'Résultats' })
const { appeler, telecharger } = useApiCampagnes()
const { quandPret, pilote } = useMoi()
const bilan = ref<Bilan | null>(null)
const moyens = ref<Moyens | null>(null)
const stats = ref<StatistiquesChaine | null>(null)
const erreur = ref('')
const envoi = ref(false)

async function charger() {
  if (!pilote.value) return
  const base = `/api/v1/campagnes/${reference.value}`
  try {
    [bilan.value, moyens.value, stats.value] = await Promise.all([
      appeler<Bilan>(`${base}/bilan`),
      appeler<Moyens>(`${base}/moyens`),
      campagne.value?.mode !== 'physique' ? appeler<StatistiquesChaine>(`${base}/statistiques`, { query: { jours: 28 } }) : null,
    ])
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

/** Les vues de tous les réseaux, comme elles peuvent se dire (« au moins » quand une part est petite). */
const vues = computed(() => sommeCumuls((bilan.value?.digital.lignes ?? []).filter(l => l.mesure === 'vues').map(l => l.declare)))
const cout = computed(() => moyens.value?.financement.cout_par_participation ?? null)
const plafond = computed(() => Math.max(1, ...(stats.value?.serie.map(j => j.vues) ?? [])))
const avecDesVues = computed(() => stats.value?.serie.some(j => j.vues > 0) ?? false)

async function rapport() {
  erreur.value = ''
  envoi.value = true
  try {
    await telecharger(`/api/v1/campagnes/${reference.value}/rapport.pdf`, `rapport-${reference.value}.pdf`)
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

const liens = computed(() => ([
  { cle: 'indicateurs', aide: 'Vos objectifs et où vous en êtes.', si: true },
  { cle: 'statistiques', aide: 'Vues par chaîne, réseau et mission.', si: pilote.value && campagne.value?.mode !== 'physique' },
  { cle: 'bilan', aide: 'Tous les totaux, les avis des bénévoles, les exports CSV et ZIP.', si: pilote.value },
] as { cle: Rubrique; aide: string; si: boolean }[]).filter(l => l.si))

quandPret(async () => {
  await chargerCampagne()
  await charger()
}, COORDINATION)
</script>

<template>
  <div class="rubrique">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <div class="entete-page">
      <h2>Résultats</h2>
      <button v-if="pilote" type="button" class="bouton" :disabled="envoi" @click="rapport">Rapport de campagne (PDF)</button>
    </div>
    <template v-if="bilan">
      <div class="tuiles">
        <div v-if="campagne?.mode !== 'physique'" class="carte tuile"><span class="chiffre">{{ lireCumul(vues) }}</span><span>vues déclarées</span></div>
        <div v-if="campagne?.mode !== 'physique'" class="carte tuile"><span class="chiffre">{{ nombre(bilan.digital.missions.declarees) }}</span><span>publications déclarées</span></div>
        <div class="carte tuile"><span class="chiffre">{{ nombre(bilan.benevoles_mobilises) }}</span><span>bénévoles mobilisés</span></div>
        <div v-if="campagne?.mode !== 'digitale'" class="carte tuile"><span class="chiffre">{{ lireCumul(bilan.activites.participations_observees) }}</span><span>participations sur le terrain</span></div>
      </div>
      <p v-if="cout && cout.valeur !== null" class="aide cout">Chaque participation sur le terrain a coûté {{ cout.exact ? '' : 'au plus ' }}{{ fcfa(cout.valeur) }}.</p>

      <section v-if="stats && avecDesVues" class="carte" aria-labelledby="titre-vues">
        <h3 id="titre-vues">Vues par jour</h3>
        <svg class="graphique" viewBox="0 0 100 40" preserveAspectRatio="none" role="img" :aria-label="`Vues par jour sur 28 jours, au plus ${nombre(plafond)} en un jour`">
          <rect
            v-for="(j, i) in stats.serie" :key="j.jour" :x="i * (100 / stats.serie.length) + 0.4" :width="100 / stats.serie.length - 0.8"
            :y="40 - (j.vues / plafond) * 38" :height="(j.vues / plafond) * 38"
          />
        </svg>
        <p class="axe aide"><span>{{ jourLong(stats.debut) }}</span><span>{{ jourLong(stats.fin) }}</span></p>
      </section>
    </template>
    <p v-else-if="pilote && !erreur" class="aide" role="status">Chargement…</p>

    <ul class="liens-rubriques">
      <li v-for="l in liens" :key="l.cle"><NuxtLink :to="adresseRubrique(reference, l.cle)" class="carte"><strong>{{ RUBRIQUES[l.cle].nom }}</strong><span class="aide">{{ l.aide }}</span></NuxtLink></li>
    </ul>

    <EvaluationCampagne v-if="pilote && campagne" :campagne="campagne" :reference="reference" @enregistree="chargerCampagne" />
  </div>
</template>

<style scoped>
h2 { margin: 0; font-size: 1.25rem; }
h3 { margin: 0 0 8px; font-size: 1.05rem; }
.tuiles { grid-template-columns: repeat(auto-fit, minmax(min(46%, 170px), 1fr)); margin-bottom: 12px; }
.cout { margin: 0 0 12px; }
.graphique { display: block; width: 100%; height: 130px; fill: var(--primaire); }
.axe { display: flex; justify-content: space-between; margin: 6px 0 0; }
</style>
