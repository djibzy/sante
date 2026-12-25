<script setup lang="ts">
import type { StatistiquesChaine } from '~/types/campagnes'

// Les statistiques d'une chaîne, comme le tableau de bord d'une chaîne vidéo : quatre chiffres,
// les vues jour par jour, les réseaux et les missions qui ont le plus porté. Tout vient des
// relevés des bénévoles ; un total qui contient un « moins de 5 » se lit « au moins ».
// L'API ne remet à un partenaire que sa chaîne, et jamais un nom de bénévole.
const props = defineProps<{ reference: string }>()
const { appeler } = useApiCampagnes()
const stats = ref<StatistiquesChaine | null>(null)
const erreur = ref('')
const chaine = ref<string>('yasal')
const jours = ref(28)
const survol = ref<number | null>(null)

async function charger() {
  erreur.value = ''
  try {
    stats.value = await appeler<StatistiquesChaine>(`/api/v1/campagnes/${props.reference}/statistiques`, {
      query: { chaine: chaine.value, jours: jours.value },
    })
    chaine.value = stats.value.chaine.id ?? 'yasal'
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

watch([chaine, jours], charger)
onMounted(charger)

// Le graphique : une barre par jour, de la hauteur des vues déclarées ce jour-là.
const HAUTEUR = 140
const plafond = computed(() => Math.max(1, ...(stats.value?.serie.map(j => j.vues) ?? [])))
const largeur = computed(() => 100 / Math.max(1, stats.value?.serie.length ?? 1))
const jourCourt = (jour: string) => jourLong(jour).split(' ').slice(1).join(' ')
const surJour = computed(() => survol.value === null ? null : stats.value?.serie[survol.value] ?? null)
const lireVues = (v: number, minimum: boolean) => (minimum ? 'au moins ' : '') + nombre(v)
</script>

<template>
  <div class="statistiques">
    <div class="filtres">
      <label v-if="(stats?.chaines.length ?? 0) > 1">
        Chaîne
        <select v-model="chaine">
          <option v-for="c in stats?.chaines ?? []" :key="c.id ?? 'yasal'" :value="c.id ?? 'yasal'">{{ c.nom }}</option>
        </select>
      </label>
      <div class="periodes" role="group" aria-label="Période">
        <button
          v-for="p in stats?.periodes ?? [7, 28, 90]" :key="p" type="button"
          :class="['bouton', 'bouton-petit', p === jours ? '' : 'bouton-secondaire']"
          :aria-pressed="p === jours" @click="jours = p"
        >{{ p }} jours</button>
      </div>
    </div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!stats && !erreur" class="aide" role="status">Chargement…</p>

    <template v-if="stats">
      <h3><span class="avatar" aria-hidden="true">{{ stats.chaine.nom.slice(0, 1) }}</span> {{ stats.chaine.nom }}</h3>
      <p class="aide">Du {{ formaterDate(stats.debut) }} au {{ formaterDate(stats.fin) }}, d'après les relevés des bénévoles (jour de publication).</p>

      <div class="tuiles">
        <div class="carte tuile">
          <span class="libelle">Vues</span>
          <strong>{{ lireCumul(stats.totaux.vues) }}</strong>
          <span v-if="reserveCumul(stats.totaux.vues)" class="aide">{{ reserveCumul(stats.totaux.vues) }}</span>
        </div>
        <div class="carte tuile">
          <span class="libelle">Réactions, partages, commentaires</span>
          <strong>{{ lireCumul(stats.totaux.interactions) }}</strong>
        </div>
        <div class="carte tuile">
          <span class="libelle">Publications</span>
          <strong>{{ stats.totaux.publications.affichage }}</strong>
          <span class="aide">dont confirmées : {{ stats.totaux.confirmees.affichage }}</span>
        </div>
        <div class="carte tuile">
          <span class="libelle">Bénévoles mobilisés</span>
          <strong>{{ stats.totaux.benevoles.affichage }}</strong>
        </div>
      </div>

      <section class="carte">
        <h4>Vues par jour</h4>
        <p class="aide survol" aria-live="polite">
          <template v-if="surJour">{{ jourLong(surJour.jour) }} : {{ lireVues(surJour.vues, surJour.minimum) }} vues, {{ nombre(surJour.interactions) }} réactions, partages et commentaires</template>
          <template v-else>Touchez une barre pour lire le jour.</template>
        </p>
        <svg
          class="graphique" :viewBox="`0 0 100 ${HAUTEUR}`" preserveAspectRatio="none"
          role="img" :aria-label="`Vues par jour, au plus ${nombre(plafond)} en un jour`"
          @mouseleave="survol = null"
        >
          <line x1="0" :y1="HAUTEUR" x2="100" :y2="HAUTEUR" class="base" />
          <g v-for="(j, i) in stats.serie" :key="j.jour">
            <rect
              :x="i * largeur + largeur * 0.12" :width="largeur * 0.76"
              :y="HAUTEUR - (j.vues / plafond) * (HAUTEUR - 6)" :height="(j.vues / plafond) * (HAUTEUR - 6)"
              rx="0.6" :class="['barre', { minimum: j.minimum, active: survol === i }]"
            />
            <rect
              :x="i * largeur" :width="largeur" y="0" :height="HAUTEUR" class="cible"
              @mouseenter="survol = i" @click="survol = i"
            />
          </g>
        </svg>
        <div class="axe aide">
          <span>{{ jourCourt(stats.serie[0]!.jour) }}</span>
          <span>{{ jourCourt(stats.serie[stats.serie.length - 1]!.jour) }}</span>
        </div>
        <details>
          <summary>Voir le tableau</summary>
          <div class="tableau-defilant">
          <table>
            <thead><tr><th>Jour</th><th>Vues</th><th>Réactions, partages, commentaires</th></tr></thead>
            <tbody>
              <tr v-for="j in stats.serie.filter(x => x.vues || x.interactions)" :key="j.jour">
                <td>{{ jourLong(j.jour) }}</td><td>{{ lireVues(j.vues, j.minimum) }}</td><td>{{ nombre(j.interactions) }}</td>
              </tr>
            </tbody>
          </table>
          </div>
        </details>
      </section>

      <div class="deux">
        <section class="carte">
          <h4>Missions qui ont le plus porté</h4>
          <p v-if="!stats.missions.length" class="aide">Aucune publication déclarée sur cette période.</p>
          <ol v-else class="classement">
            <li v-for="m in stats.missions" :key="m.offre_id">
              <strong>{{ m.titre }}</strong>
              <span class="aide">{{ lireCumul(m.vues) }} vues · {{ m.publications.affichage }} publication{{ m.publications.valeur === 1 ? '' : 's' }}</span>
            </li>
          </ol>
        </section>
        <section class="carte">
          <h4>Par réseau</h4>
          <p v-if="!stats.reseaux.length" class="aide">Rien à répartir pour le moment.</p>
          <div v-else class="tableau-defilant">
          <table>
            <thead><tr><th>Réseau</th><th>Publications</th><th>Vues</th><th>Interactions</th></tr></thead>
            <tbody>
              <tr v-for="r in stats.reseaux" :key="r.reseau">
                <td>{{ r.nom_reseau }}</td><td>{{ r.publications.affichage }}</td><td>{{ lireCumul(r.vues) }}</td><td>{{ lireCumul(r.interactions) }}</td>
              </tr>
            </tbody>
          </table>
          </div>
        </section>
      </div>

      <section v-if="stats.totaux.mesures.length" class="carte">
        <h4>Tous les compteurs : déclaré et confirmé</h4>
        <p class="aide">« Confirmé » : ce que l'équipe a relu sur la preuve. Le déclaré peut encore bouger.</p>
        <div class="tableau-defilant">
        <table>
          <thead><tr><th>Compteur</th><th>Déclaré</th><th>Confirmé</th></tr></thead>
          <tbody>
            <tr v-for="m in stats.totaux.mesures" :key="m.mesure">
              <td>{{ m.libelle }}</td><td>{{ lireCumul(m.declare) }}</td><td>{{ lireCumul(m.confirme) }}</td>
            </tr>
          </tbody>
        </table>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.filtres { display: flex; flex-wrap: wrap; gap: 10px; align-items: end; justify-content: space-between; margin-bottom: 10px; }
.periodes { display: flex; gap: 6px; }
h3 { display: flex; align-items: center; gap: 8px; }
.avatar { display: inline-grid; place-items: center; width: 32px; height: 32px; border-radius: 50%; background: var(--primaire); color: #fff; font-size: .95rem; }
.tuiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin: 10px 0; }
.tuile { display: flex; flex-direction: column; gap: 4px; }
.tuile .libelle { color: var(--texte-doux); font-size: .9rem; }
.tuile strong { font-size: 1.6rem; line-height: 1.1; }
.graphique { width: 100%; height: 160px; display: block; }
.graphique .base { stroke: var(--bordure); stroke-width: 1; vector-effect: non-scaling-stroke; }
.barre { fill: var(--primaire); }
.barre.minimum { fill: var(--primaire-clair); }
.barre.active { fill: var(--primaire-fonce); }
.cible { fill: transparent; cursor: pointer; }
.axe { display: flex; justify-content: space-between; }
.survol { min-height: 1.4em; }
.deux { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: 10px; }
.classement { padding-left: 1.2em; }
.classement li { margin-bottom: 8px; }
.classement li span { display: block; }
table { width: 100%; border-collapse: collapse; }
/* Trois colonnes au moins : au-delà de l'écran, le tableau défile, jamais la page. */
th, td { text-align: left; padding: 6px 4px; border-bottom: 1px solid var(--bordure); }
section.carte { margin-bottom: 10px; }
</style>
