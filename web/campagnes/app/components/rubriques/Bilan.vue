<script setup lang="ts">
import type { Bilan } from '~/types/campagnes'

// Le bilan : ce qui était prévu, ce qui est déclaré, ce qui est relu. Des totaux seulement.
const { reference, campagne, chargerCampagne } = useCampagne()
useSeoMeta({ title: 'Bilan', robots: 'noindex' })
const { appeler, telecharger } = useApiCampagnes()
const { quandPret } = useMoi()
const bilan = ref<Bilan | null>(null)
const erreur = ref('')

const total = (genre: 'physique' | 'digitale') =>
  (bilan.value?.missions[genre] ?? []).filter(m => m.statut !== 'annulee').reduce((somme, m) => somme + m.nombre, 0)
const compte = (genre: 'physique' | 'digitale', statut: string) =>
  bilan.value?.missions[genre].find(m => m.statut === statut)?.nombre ?? 0

const imprimer = () => window.print()

async function exporter() {
  try {
    await telecharger(`/api/v1/campagnes/${reference.value}/bilan.csv`, `bilan-${reference.value}.csv`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

const avecFichiers = ref(false)

/** L'archive de la campagne : tout ce qui n'est pas nominatif, pour la garder hors de l'outil. */
async function archive() {
  try {
    await telecharger(
      `/api/v1/campagnes/${reference.value}/export.zip${avecFichiers.value ? '?fichiers=true' : ''}`,
      `campagne-${reference.value}.zip`,
    )
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

async function rapport() {
  try {
    await telecharger(`/api/v1/campagnes/${reference.value}/rapport.pdf`, `rapport-${reference.value}.pdf`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

quandPret(async () => {
  await chargerCampagne()
  try {
    bilan.value = await appeler<Bilan>(`/api/v1/campagnes/${reference.value}/bilan`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}, PILOTAGE)
</script>

<template>
  <div class="rubrique">
    <AccesRole :roles="PILOTAGE">
      <div class="entete-page">
        <h2>Bilan</h2>
        <div class="boutons actions">
          <button type="button" class="bouton bouton-secondaire bouton-petit" @click="rapport">Rapport (PDF)</button>
          <button type="button" class="bouton bouton-secondaire bouton-petit" @click="exporter">Exporter le digital (CSV)</button>
          <button type="button" class="bouton bouton-discret" @click="imprimer">Imprimer</button>
        </div>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div class="carte archive">
        <div>
          <strong>Garder la campagne hors de l'outil</strong>
          <p class="aide">Toute la campagne en ZIP, sans aucun nom de bénévole.</p>
          <label class="case"><input v-model="avecFichiers" type="checkbox"><span>Joindre les fichiers de la campagne, s'ils ne pèsent pas trop.</span></label>
        </div>
        <button type="button" class="bouton bouton-secondaire" @click="archive">Exporter la campagne (ZIP)</button>
      </div>
      <template v-if="bilan">
        <p class="rappel">
          <template v-if="bilan.fige_le">Bilan figé le {{ formaterDate(bilan.fige_le) }}, avant l'effacement des données nominatives. </template>
          {{ bilan.lecture }}
        </p>
        <h3>Terrain</h3>
        <div class="tuiles">
          <div class="carte tuile"><span class="chiffre">{{ bilan.activites.realisees }} / {{ bilan.activites.nombre }}</span><span>activité{{ bilan.activites.nombre > 1 ? 's' : '' }} réalisée{{ bilan.activites.nombre > 1 ? 's' : '' }}<template v-if="bilan.activites.annulees"> ({{ bilan.activites.annulees }} annulée{{ bilan.activites.annulees > 1 ? 's' : '' }})</template></span></div>
          <div class="carte tuile"><span class="chiffre">{{ nombre(bilan.activites.participations_prevues) }}</span><span>participations prévues</span></div>
          <div class="carte tuile">
            <span class="chiffre">{{ lireCumul(bilan.activites.participations_observees) }}</span>
            <span>participations observées<template v-if="reserveCumul(bilan.activites.participations_observees)"> ({{ reserveCumul(bilan.activites.participations_observees) }})</template></span>
          </div>
        </div>
        <template v-if="bilan.directs && bilan.contenus && (bilan.directs.nombre || bilan.contenus.nombre || bilan.creations?.nombre)">
          <h3>Diffusion</h3>
          <div class="tuiles">
            <div class="carte tuile"><span class="chiffre">{{ bilan.contenus.publies }} / {{ bilan.contenus.nombre }}</span><span>contenu{{ bilan.contenus.nombre > 1 ? 's' : '' }} publié{{ bilan.contenus.nombre > 1 ? 's' : '' }} ({{ bilan.contenus.prets }} validé{{ bilan.contenus.prets > 1 ? 's' : '' }})</span></div>
            <div class="carte tuile"><span class="chiffre">{{ bilan.directs.realisees }} / {{ bilan.directs.nombre }}</span><span>direct{{ bilan.directs.nombre > 1 ? 's' : '' }} en ligne tenu{{ bilan.directs.nombre > 1 ? 's' : '' }}</span></div>
            <div v-if="bilan.creations?.nombre" class="carte tuile"><span class="chiffre">{{ bilan.creations.realisees }} / {{ bilan.creations.nombre }}</span><span>création{{ bilan.creations.nombre > 1 ? 's' : '' }} de contenu terminée{{ bilan.creations.nombre > 1 ? 's' : '' }}</span></div>
            <div v-if="bilan.directs.nombre" class="carte tuile">
              <span class="chiffre">{{ lireCumul(bilan.directs.participations_observees) }}</span>
              <span>vues ou participations aux directs<template v-if="reserveCumul(bilan.directs.participations_observees)"> ({{ reserveCumul(bilan.directs.participations_observees) }})</template></span>
            </div>
          </div>
        </template>
        <h3>Bénévoles</h3>
        <div class="tuiles">
          <div class="carte tuile"><span class="chiffre">{{ bilan.benevoles_mobilises }}</span><span>bénévole{{ bilan.benevoles_mobilises > 1 ? 's' : '' }} avec au moins une mission</span></div>
          <div v-if="bilan.formations" class="carte tuile"><span class="chiffre">{{ bilan.formations.benevoles_formes }}</span><span>bénévole{{ bilan.formations.benevoles_formes > 1 ? 's' : '' }} formé{{ bilan.formations.benevoles_formes > 1 ? 's' : '' }} ({{ bilan.formations.realisees }} formation{{ bilan.formations.realisees > 1 ? 's' : '' }} tenue{{ bilan.formations.realisees > 1 ? 's' : '' }} sur {{ bilan.formations.nombre }})</span></div>
          <div class="carte tuile"><span class="chiffre">{{ compte('physique', 'realisee') }} / {{ total('physique') }}</span><span>mission{{ total('physique') > 1 ? 's' : '' }} de terrain réalisée{{ total('physique') > 1 ? 's' : '' }}</span></div>
          <div class="carte tuile"><span class="chiffre">{{ String(bilan.heures_declarees).replace('.', ',') }} h</span><span>déclarées par la coordination</span></div>
          <div class="carte tuile"><span class="chiffre">{{ total('digitale') }}</span><span>mission{{ total('digitale') > 1 ? 's' : '' }} digitale{{ total('digitale') > 1 ? 's' : '' }} choisie{{ total('digitale') > 1 ? 's' : '' }}</span></div>
        </div>
        <template v-if="bilan.avis">
          <h3>Avis des bénévoles</h3>
          <div class="carte fiche">
            <p v-if="bilan.avis.reponses === null" class="aide">
              {{ bilan.avis.affichage === 'moins de 5' ? 'Moins de 5 avis reçus : rien n\'est affiché en dessous de cinq réponses, pour que personne ne soit reconnu.' : 'Aucun avis reçu. Les bénévoles donnent le leur depuis leur espace, la dernière semaine de la campagne.' }}
            </p>
            <template v-else>
              <p class="aide">{{ bilan.avis.reponses }} avis reçus. Part des réponses « Plutôt oui » et « Tout à fait » :</p>
              <ul class="avis">
                <li v-for="q in bilan.avis.questions" :key="q.cle"><strong>{{ q.favorables }} %</strong> · {{ q.libelle }}</li>
              </ul>
            </template>
          </div>
        </template>
        <h3>Digital</h3>
        <div class="carte fiche">
          <TableauSynthese :lignes="bilan.digital.lignes" legende="Compteurs digitaux : cible, déclaré, relu" />
          <p class="aide">
            {{ bilan.digital.missions.declarees }} relevé(s) compté(s), dont {{ bilan.digital.missions.relues }} avec une version relue
            et {{ bilan.digital.missions.a_relire }} à relire ; {{ bilan.digital.missions.non_retenues }} dernière(s) déclaration(s) non retenue(s).
            {{ bilan.digital.avertissement }}
          </p>
        </div>
      </template>
    </AccesRole>
  </div>
</template>

<style scoped>
h2 { margin: 0; }
h3 { margin: 1.2rem 0 0.6rem; font-size: 1.1rem; }
.tuile .chiffre { font-size: 1.6rem; }
.avis { margin: 0; padding-left: 1.2em; display: grid; gap: 4px; }
.archive { display: flex; flex-wrap: wrap; gap: 12px 20px; align-items: center; justify-content: space-between; padding: 14px 16px; margin-bottom: 14px; }
.archive > div { flex: 1 1 320px; }
.archive p { margin: 2px 0 6px; }
@media print { .archive { display: none; } }
@media print { .actions, .onglets { display: none; } }
</style>
