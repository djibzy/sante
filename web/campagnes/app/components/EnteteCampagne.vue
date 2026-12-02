<script setup lang="ts">
import type { Campagne } from '~/types/campagnes'

// Titre d'une campagne et ses onglets, selon le mode (terrain, digital) et mon rôle.
const props = defineProps<{ campagne: Campagne | null; reference: string; erreur?: string }>()
const { pilote } = useMoi()
const route = useRoute()
const base = computed(() => `/campagnes/${props.reference}`)
const digital = computed(() => props.campagne?.mode !== 'physique')
const couleur = computed(() => ({
  'pastille-attente': props.campagne?.cycle === 'brouillon' || props.campagne?.cycle === 'archivee',
  'pastille-accent': props.campagne?.cycle === 'pret',
  'pastille-succes': props.campagne?.cycle === 'en_cours',
}))

interface Rubrique { nom: string; chemin: string; mots: string; onglet: boolean; aussi?: string }
// Les rubriques de la campagne : les onglets, et ce que l'on y trouve (pour la recherche).
// Une campagne digitale a aussi ses formations et ses directs : les activités et leurs missions
// sont de tous les modes.
const rubriques = computed<Rubrique[]>(() => {
  const b = base.value
  const toutes: (Rubrique & { si?: boolean })[] = [
    { nom: 'Vue d\'ensemble', chemin: b, onglet: true, mots: 'étape, lancement, prérequis, validations, à traiter aujourd\'hui, invitation des bénévoles, évaluation, rapport PDF, supprimer' },
    { nom: 'Cadrage', chemin: `${b}/cadrage`, onglet: false, si: pilote.value, mots: 'nom, dates, public, objectif, lieux, canaux, structure, recrutement, conservation des données' },
    { nom: 'Plan', chemin: `${b}/plan`, onglet: true, mots: 'actions, tâches, responsables, échéances, retards, blocages, risques' },
    { nom: 'Activités', chemin: `${b}/activites`, onglet: true, mots: 'séances, causeries, formations, directs, lieu, autorisation, matériel, participation, comptage' },
    { nom: 'Missions', chemin: `${b}/missions`, onglet: true, aussi: '/presences', mots: 'bénévoles affectés, équipe, présences, heures, feuille de présence, attestation' },
    { nom: 'Contenus', chemin: `${b}/contenus`, onglet: true, si: pilote.value, mots: 'messages, textes, validation, relecture, calendrier des publications, pré-test' },
    { nom: 'Digital', chemin: `${b}/digital`, onglet: true, si: digital.value, mots: 'plan du jour, offres, missions digitales, réseaux sociaux, objectifs' },
    { nom: 'Relevés', chemin: `${b}/releves`, onglet: true, si: pilote.value && digital.value, mots: 'publications déclarées, vues, partages, relecture, liens' },
    { nom: 'Indicateurs', chemin: `${b}/indicateurs`, onglet: true, mots: 'mesure, cibles, valeurs par semaine, suivi, résultats' },
    { nom: 'Moyens', chemin: `${b}/moyens`, onglet: true, si: pilote.value, mots: 'budget, dépenses, postes, financement, partenariats, promesses, contreparties, relances' },
    { nom: 'Fichiers', chemin: `${b}/fichiers`, onglet: true, mots: 'supports, kits, visuels, scripts, quiz, questionnaire, logo, identité visuelle, preuves, téléchargement' },
    { nom: 'Signalements', chemin: `${b}/signalements`, onglet: true, si: pilote.value, mots: 'problèmes signalés par les bénévoles, incidents, réponses' },
    { nom: 'Bilan', chemin: `${b}/bilan`, onglet: true, si: pilote.value, mots: 'synthèse, totaux, avis des bénévoles, export, archive ZIP, PDF' },
  ]
  return toutes.filter(r => r.si !== false)
})

const chemin = computed(() => route.path.toLowerCase())
function actif(r: Rubrique): boolean {
  const ici = r.chemin.toLowerCase()
  if (r.chemin === base.value) return chemin.value === ici
  return chemin.value.startsWith(ici) || (!!r.aussi && chemin.value.endsWith(r.aussi))
}

// « Aller à… » : la personne tape ce qu'elle cherche (« budget », « présences », « export »),
// la rubrique qui en parle s'ouvre.
const recherche = ref('')
const introuvable = ref(false)
const sansAccent = (texte: string) => texte.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
const proposition = (r: Rubrique) => `${r.nom} : ${r.mots}`

async function aller() {
  const cherche = sansAccent(recherche.value.trim())
  introuvable.value = false
  if (!cherche) return
  const trouvee = rubriques.value.find(r => sansAccent(proposition(r)) === cherche)
    ?? rubriques.value.find(r => sansAccent(r.nom).startsWith(cherche))
    ?? rubriques.value.find(r => sansAccent(proposition(r)).includes(cherche))
  if (!trouvee) {
    introuvable.value = true
    return
  }
  recherche.value = ''
  await navigateTo(trouvee.chemin)
}
</script>

<template>
  <div>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p class="sur-titre"><NuxtLink to="/campagnes">Campagnes</NuxtLink> · {{ reference }}</p>
    <div class="entete-page">
      <h1>{{ campagne?.nom ?? 'Campagne' }}</h1>
      <span v-if="campagne" class="pastille" :class="couleur">{{ campagne.libelle_cycle }}</span>
    </div>
    <p v-if="campagne" class="rappel">
      {{ periode(campagne.debut_le, campagne.fin_le) }}<template v-if="campagne.commune"> · {{ campagne.commune }}</template>
      <template v-if="!campagne.ouverte"> · clôturée : plus de modification</template>
    </p>
    <p v-if="campagne?.nominatif_efface_le" class="alerte alerte-info" role="note">
      Fin de conservation : les missions, les relevés et les accès des bénévoles de cette campagne
      ont été effacés le {{ formaterDate(campagne.nominatif_efface_le) }}. Le bilan reste, figé à cette date.
    </p>
    <template v-if="campagne">
      <nav class="onglets" aria-label="Rubriques de la campagne">
        <NuxtLink v-for="r in rubriques.filter(r => r.onglet)" :key="r.chemin" :to="r.chemin" :class="{ actif: actif(r) }">{{ r.nom }}</NuxtLink>
      </nav>
      <form class="aller" role="search" @submit.prevent="aller">
        <label for="aller-a" class="visuellement-cache">Chercher une rubrique de la campagne</label>
        <input
          id="aller-a" v-model="recherche" type="search" list="rubriques-campagne" maxlength="60" autocomplete="off"
          placeholder="Aller à… (budget, présences, export)" @change="aller"
        >
        <datalist id="rubriques-campagne">
          <option v-for="r in rubriques" :key="r.chemin" :value="proposition(r)" />
        </datalist>
        <span v-if="introuvable" class="aide" role="status">Aucune rubrique ne parle de cela. Essayez un autre mot.</span>
      </form>
    </template>
  </div>
</template>

<style scoped>
.aller { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; margin: -4px 0 16px; }
.aller input {
  width: min(100%, 330px); min-height: 38px; padding: 0 0.9em; border: 1.5px solid var(--bordure);
  border-radius: 999px; background: var(--surface); font: inherit; font-size: 0.95rem; color: inherit;
}
.aller input:focus { outline: 3px solid var(--primaire-clair); border-color: var(--primaire); }
.aller .aide { margin: 0; }
@media print { .aller { display: none; } }
</style>
