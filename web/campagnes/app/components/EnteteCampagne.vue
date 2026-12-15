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
  'pastille-accent': props.campagne?.cycle === 'pret' || props.campagne?.cycle === 'en_pause',
  'pastille-succes': props.campagne?.cycle === 'en_cours',
}))

type Groupe = 'jour' | 'preparer' | 'equipe' | 'resultats'
interface Rubrique { nom: string; chemin: string; mots: string; groupe: Groupe; aussi?: string }
// Quatre groupes au lieu d'une douzaine d'onglets : ce qui se passe aujourd'hui, ce qui est
// programmé, l'équipe, les résultats. Chacun ne voit que les rubriques de son rôle (l'API vérifie).
const GROUPES: { cle: Groupe; nom: string }[] = [
  { cle: 'jour', nom: 'Aujourd\'hui' }, { cle: 'preparer', nom: 'Programmation' },
  { cle: 'equipe', nom: 'Équipe' }, { cle: 'resultats', nom: 'Résultats' },
]
const rubriques = computed<Rubrique[]>(() => {
  const b = base.value
  const toutes: (Rubrique & { si?: boolean })[] = [
    { nom: 'Publier une mission', chemin: `${b}/publier`, groupe: 'jour', si: pilote.value && digital.value, mots: 'publier, nouvelle mission, texte, visuel, vidéo, réseaux, programmer, longue durée, mission du jour' },
    { nom: pilote.value ? 'Lancer la journée' : 'Publications du jour', chemin: `${b}/aujourdhui`, groupe: 'jour', si: digital.value, mots: 'mission du jour, envoyer, texte du jour, qui a publié, relancer, bénévoles du jour, WhatsApp' },
    { nom: pilote.value ? 'À valider' : 'Vue d\'ensemble', chemin: b, groupe: 'jour', mots: 'étape, lancement, prérequis, validations, textes à valider, chiffres déclarés, relevés à confirmer, tout confirmer, à traiter aujourd\'hui, invitation des bénévoles, évaluation, rapport PDF, supprimer' },
    { nom: 'Tableau du jour', chemin: `${b}/tableau`, groupe: 'jour', mots: 'coordinateurs, à faire, demandes, preuves manquantes, relancer, programmées, jours sans plan' },
    { nom: 'Cadrage', chemin: `${b}/cadrage`, groupe: 'preparer', si: pilote.value, mots: 'nom, dates, public, objectif, lieux, canaux, structure, recrutement, conservation des données' },
    { nom: 'Plan', chemin: `${b}/plan`, groupe: 'preparer', mots: 'actions, tâches, responsables, échéances, retards, blocages, risques' },
    { nom: 'Bibliothèque', chemin: `${b}/bibliotheque`, groupe: 'preparer', mots: 'chaînes, partenaires, textes publiés, visuels, vidéos, télécharger, retirer' },
    { nom: 'Textes et versions', chemin: `${b}/contenus`, groupe: 'preparer', si: pilote.value, mots: 'contenus, messages, textes, validation, relecture, versions, calendrier des publications, pré-test' },
    { nom: 'Publications', chemin: `${b}/digital`, groupe: 'preparer', si: digital.value, mots: 'plan du jour, offres, missions digitales, réseaux sociaux, objectifs' },
    { nom: 'Fichiers', chemin: `${b}/fichiers`, groupe: 'preparer', mots: 'supports, kits, visuels, vidéos, scripts, quiz, questionnaire, logo, identité visuelle, preuves, téléchargement' },
    { nom: 'Budget', chemin: `${b}/moyens`, groupe: 'preparer', si: pilote.value, mots: 'moyens, budget, dépenses, postes, financement, partenariats, promesses, contreparties, relances' },
    { nom: 'Bénévoles par niveau', chemin: `${b}/benevoles`, groupe: 'equipe', mots: 'classement, niveau, priorité, actifs, fiabilité, relancer, preuves manquantes, base des bénévoles' },
    { nom: 'Missions', chemin: `${b}/missions`, groupe: 'equipe', aussi: '/presences', mots: 'bénévoles affectés, équipe, présences, heures, feuille de présence, attestation' },
    { nom: 'Activités', chemin: `${b}/activites`, groupe: 'equipe', mots: 'séances, causeries, formations, directs, lieu, autorisation, matériel, participation, comptage' },
    { nom: 'Signalements', chemin: `${b}/signalements`, groupe: 'equipe', si: pilote.value, mots: 'problèmes signalés par les bénévoles, incidents, réponses' },
    { nom: 'Relevés', chemin: `${b}/releves`, groupe: 'resultats', si: pilote.value && digital.value, mots: 'publications déclarées, vues, partages, relecture, liens' },
    { nom: 'Statistiques', chemin: `${b}/statistiques`, groupe: 'resultats', si: pilote.value && digital.value, mots: 'chaînes, partenaires, YASAL, vues, réactions, partages, publications, bénévoles mobilisés, 7 jours, 28 jours, 90 jours, analytics' },
    { nom: 'Indicateurs', chemin: `${b}/indicateurs`, groupe: 'resultats', mots: 'mesure, cibles, valeurs par semaine, suivi, résultats' },
    { nom: 'Bilan', chemin: `${b}/bilan`, groupe: 'resultats', si: pilote.value, mots: 'synthèse, totaux, avis des bénévoles, export, archive ZIP, PDF' },
  ]
  return toutes.filter(r => r.si !== false)
})

const chemin = computed(() => route.path.toLowerCase())
function actif(r: Rubrique): boolean {
  const ici = r.chemin.toLowerCase()
  if (r.chemin === base.value) return chemin.value === ici
  return chemin.value.startsWith(ici) || (!!r.aussi && chemin.value.endsWith(r.aussi))
}

const groupeActif = computed<Groupe>(() => rubriques.value.find(r => actif(r))?.groupe ?? 'jour')
const groupes = computed(() => GROUPES
  .map(g => ({ ...g, rubriques: rubriques.value.filter(r => r.groupe === g.cle) }))
  .filter(g => g.rubriques.length))
const sousRubriques = computed(() => groupes.value.find(g => g.cle === groupeActif.value)?.rubriques ?? [])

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
  <div class="entete-campagne" :style="campagne?.identite?.couleur ? { '--campagne': campagne.identite.couleur } : undefined">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p class="sur-titre"><NuxtLink to="/campagnes">Campagnes</NuxtLink> · {{ reference }}</p>
    <div class="entete-page identite">
      <LogoCampagne v-if="campagne" :reference="reference" :nom="campagne.nom" :identite="campagne.identite" :version="campagne.revision" :taille="52" />
      <div class="titres">
        <h1>{{ campagne?.nom ?? 'Campagne' }}</h1>
        <p v-if="campagne?.identite?.slogan" class="slogan">{{ campagne.identite.slogan }}</p>
      </div>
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
      <nav class="groupes" aria-label="Parties de la campagne">
        <NuxtLink
          v-for="g in groupes" :key="g.cle" :to="g.rubriques[0]!.chemin"
          :class="{ actif: g.cle === groupeActif }" :aria-current="g.cle === groupeActif ? 'true' : undefined"
        >
          {{ g.nom }}
        </NuxtLink>
      </nav>
      <nav v-if="sousRubriques.length > 1" class="onglets" aria-label="Rubriques">
        <NuxtLink v-for="r in sousRubriques" :key="r.chemin" :to="r.chemin" :class="{ actif: actif(r) }">{{ r.nom }}</NuxtLink>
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
.entete-campagne { --campagne: var(--primaire); }
.identite { align-items: center; gap: 12px; padding-bottom: 10px; border-bottom: 4px solid var(--campagne); }
.titres { flex: 1; min-width: 0; }
.titres h1 { margin: 0; }
.slogan { margin: 2px 0 0; color: var(--campagne); font-weight: 700; }
.groupes { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(46%, 120px), 1fr)); gap: 4px; margin: 6px 0 10px; padding: 4px; border-radius: 12px; background: var(--fond-doux); }
.groupes a { padding: 9px 10px; border-radius: 9px; text-align: center; font-weight: 700; color: var(--texte); text-decoration: none; }
.groupes a:hover { background: var(--surface); }
.groupes a.actif { background: var(--surface); color: var(--campagne); box-shadow: var(--ombre); }
.aller { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; margin: -4px 0 16px; }
.aller input {
  width: min(100%, 330px); min-height: 38px; padding: 0 0.9em; border: 1.5px solid var(--bordure);
  border-radius: 999px; background: var(--surface); font: inherit; font-size: 0.95rem; color: inherit;
}
.aller input:focus { outline: 3px solid var(--primaire-clair); border-color: var(--primaire); }
.aller .aide { margin: 0; }
@media print { .aller { display: none; } }
</style>
