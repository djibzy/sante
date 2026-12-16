<script setup lang="ts">
import type { TableauDuJour } from '~/types/campagnes'

// Le tableau du jour des coordinateurs : ce qui attend une action aujourd'hui, en nombres, avec
// un lien vers l'écran où agir. Aucun nom ici : ils sont un clic plus loin.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Tableau du jour', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret, pilote } = useMoi()
const tableau = ref<TableauDuJour | null>(null)
const erreur = ref('')
const b = computed(() => `/campagnes/${reference.value}`)

async function charger() {
  try {
    tableau.value = await appeler<TableauDuJour>(`/api/v1/campagnes/${reference.value}/tableau-du-jour`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

/** « 18:00 », à l'heure du Mali (UTC). */
const heure = (iso: string | null) => (iso ? new Date(iso).toISOString().slice(11, 16) : '')
const pluriel = (n: number, mot: string) => `${n} ${mot}${n > 1 ? 's' : ''}`

// Ce qui demande une action, du plus urgent au moins urgent ; une tuile verte quand tout va bien.
const urgences = computed(() => {
  const t = tableau.value
  if (!t) return []
  const liste: { texte: string; lien: string; action: string }[] = []
  if (t.demandes) liste.push({ texte: `${pluriel(t.demandes, 'demande')} d'accès en attente`, lien: '/acces', action: 'Examiner' })
  if (t.campagne.digital && t.digital.preuves_manquantes) {
    liste.push({ texte: `${pluriel(t.digital.preuves_manquantes, 'publication')} sans preuve (${pluriel(t.digital.benevoles_sans_preuve, 'bénévole')}, 7 derniers jours)`, lien: `${b.value}/aujourdhui`, action: 'Relancer' })
  }
  if (t.benevoles.a_relancer) liste.push({ texte: `${pluriel(t.benevoles.a_relancer, 'bénévole')} à relancer`, lien: `${b.value}/benevoles`, action: 'Voir qui' })
  if (pilote.value && t.digital.releves_a_relire) liste.push({ texte: `${pluriel(t.digital.releves_a_relire, 'relevé')} à relire`, lien: `${b.value}/releves`, action: 'Relire' })
  if (t.terrain.presences_a_noter) liste.push({ texte: `Présences à noter pour ${pluriel(t.terrain.presences_a_noter, 'activité')} passée${t.terrain.presences_a_noter > 1 ? 's' : ''}`, lien: `${b.value}/presences`, action: 'Noter' })
  if (t.digital.jours_sans_plan.length) liste.push({ texte: `${pluriel(t.digital.jours_sans_plan.length, 'jour')} sans publication prévue cette semaine`, lien: `${b.value}/digital`, action: 'Programmer' })
  return liste
})

quandPret(() => Promise.all([chargerCampagne(), charger()]), COORDINATION)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <h2>Tableau du jour</h2>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <template v-if="tableau">
        <p v-if="tableau.campagne.en_pause" class="alerte alerte-info" role="note">
          La campagne est en pause : aucun bénévole ne prend de nouvelle mission et aucun rappel ne part.
        </p>

        <h3>À faire</h3>
        <p v-if="!urgences.length" class="alerte alerte-succes" role="status">Rien n'attend : tout est à jour.</p>
        <ul v-else class="urgences">
          <li v-for="u in urgences" :key="u.texte" class="carte ligne">
            <span>{{ u.texte }}</span>
            <NuxtLink :to="u.lien" class="bouton bouton-secondaire bouton-petit">{{ u.action }}</NuxtLink>
          </li>
        </ul>

        <div class="grille">
          <article v-if="tableau.campagne.digital" class="carte">
            <h3>Publications</h3>
            <p v-if="tableau.digital.plan_du_jour">
              Aujourd'hui : <strong>{{ tableau.digital.plan_du_jour.libelle_etat }}</strong>
              <template v-if="tableau.digital.plan_du_jour.etat === 'programme'"> (ouvre à {{ heure(tableau.digital.plan_du_jour.ouvre_le) }})</template>
              <template v-else-if="tableau.digital.plan_du_jour.etat === 'ouvert' && estAujourdHui(tableau.digital.plan_du_jour.fermeture)"> jusqu'à {{ heure(tableau.digital.plan_du_jour.fermeture) }}</template>
            </p>
            <p v-else>Aucune publication prévue aujourd'hui.</p>
            <p>{{ pluriel(tableau.digital.prises_aujourdhui, 'publication') }} prise{{ tableau.digital.prises_aujourdhui > 1 ? 's' : '' }} aujourd'hui, {{ tableau.digital.declarees_aujourdhui }} déclarée{{ tableau.digital.declarees_aujourdhui > 1 ? 's' : '' }}.</p>
            <template v-if="tableau.digital.programmes.length">
              <p class="aide">Programmées :</p>
              <ul>
                <li v-for="p in tableau.digital.programmes" :key="p.id">{{ jourLong(p.jour) }}, ouverture à {{ heure(p.ouvre_le) }}<template v-if="p.ferme_le || p.fermeture.slice(0, 10) === p.jour">, fermeture à {{ heure(p.fermeture) }}</template></li>
              </ul>
            </template>
            <NuxtLink :to="`${b}/aujourdhui`">Publications du jour →</NuxtLink>
          </article>

          <article v-if="tableau.campagne.terrain" class="carte">
            <h3>Terrain, 3 prochains jours</h3>
            <p v-if="!tableau.terrain.activites.length">Aucune activité prévue.</p>
            <ul v-else>
              <li v-for="a in tableau.terrain.activites" :key="a.id">
                <strong>{{ a.titre }}</strong> · {{ jourLong(a.jour) }}<template v-if="a.heure_debut"> à {{ a.heure_debut.slice(0, 5) }}</template><template v-if="a.lieu"> · {{ a.lieu }}</template>
                · <span :class="{ manque: !a.benevoles }">{{ pluriel(a.benevoles, 'bénévole') }}</span>
              </li>
            </ul>
            <NuxtLink :to="`${b}/missions`">Missions →</NuxtLink>
          </article>

          <article class="carte">
            <h3>Bénévoles</h3>
            <p><strong>{{ tableau.benevoles.habilites }}</strong> bénévole{{ tableau.benevoles.habilites > 1 ? 's' : '' }} sur la campagne, dont {{ tableau.benevoles.a_relancer }} à relancer.</p>
            <NuxtLink :to="`${b}/benevoles`">Bénévoles par niveau →</NuxtLink>
          </article>
        </div>
      </template>
    </AccesRole>
  </section>
</template>

<style scoped>
h2 { margin-top: 0; }
.urgences { list-style: none; padding: 0; display: grid; gap: 8px; }
.urgences li { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.grille { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr)); gap: 12px; margin-top: 16px; }
.grille h3 { margin-top: 0; }
.manque { color: var(--danger, #b42318); font-weight: 600; }
</style>
