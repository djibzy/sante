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

type Groupe = 'programmation' | 'suivi' | 'evaluation' | 'preparation'
interface Rubrique { nom: string; chemin: string; groupe: Groupe; aussi?: string }
// Le cycle d'une campagne (P-Process) : on prépare une fois, puis on ne fait que programmer,
// suivre et évaluer. Une campagne lancée montre d'abord ces trois parties ; la préparation passe
// en dernier. Chacun ne voit que les rubriques de son rôle (l'API vérifie).
// « Programmation » est une seule page organisée, sans sous-menu : ses rubriques (publier,
// calendrier, journée, activités, missions) s'ouvrent depuis cette page, qui reste allumée.
const NOMS: Record<Groupe, string> = {
  programmation: 'Programmation', suivi: 'Suivi', evaluation: 'Évaluation', preparation: 'Préparation',
}
const enPreparation = computed(() => props.campagne?.cycle === 'brouillon' || props.campagne?.cycle === 'pret')
const ORDRE = computed<Groupe[]>(() => enPreparation.value
  ? ['preparation', 'programmation', 'suivi', 'evaluation']
  : ['programmation', 'suivi', 'evaluation', 'preparation'])
const rubriques = computed<Rubrique[]>(() => {
  const b = base.value
  const toutes: (Rubrique & { si?: boolean })[] = [
    { nom: 'Programmation', chemin: `${b}/programmation`, groupe: 'programmation' },
    { nom: 'Publier ou programmer', chemin: `${b}/publier`, groupe: 'programmation', si: pilote.value && digital.value },
    { nom: 'Calendrier', chemin: `${b}/digital`, groupe: 'programmation', si: digital.value },
    { nom: pilote.value ? 'Lancer la journée' : 'Publications du jour', chemin: `${b}/aujourdhui`, groupe: 'programmation', si: digital.value },
    { nom: 'Activités', chemin: `${b}/activites`, groupe: 'programmation' },
    { nom: 'Missions', chemin: `${b}/missions`, groupe: 'programmation', aussi: '/presences' },
    { nom: 'Tableau du jour', chemin: `${b}/tableau`, groupe: 'suivi' },
    { nom: pilote.value ? 'À valider' : 'Vue d\'ensemble', chemin: b, groupe: 'suivi' },
    { nom: 'Relevés', chemin: `${b}/releves`, groupe: 'suivi', si: pilote.value && digital.value },
    { nom: 'Indicateurs', chemin: `${b}/indicateurs`, groupe: 'suivi' },
    { nom: 'Bénévoles', chemin: `${b}/benevoles`, groupe: 'suivi' },
    { nom: 'Signalements', chemin: `${b}/signalements`, groupe: 'suivi', si: pilote.value },
    { nom: 'Statistiques', chemin: `${b}/statistiques`, groupe: 'evaluation', si: pilote.value && digital.value },
    { nom: 'Bilan et rapport', chemin: `${b}/bilan`, groupe: 'evaluation', si: pilote.value },
    { nom: 'Cadrage', chemin: `${b}/cadrage`, groupe: 'preparation', si: pilote.value },
    { nom: 'Plan', chemin: `${b}/plan`, groupe: 'preparation' },
    { nom: 'Textes à valider', chemin: `${b}/contenus`, groupe: 'preparation', si: pilote.value },
    { nom: 'Bibliothèque', chemin: `${b}/bibliotheque`, groupe: 'preparation' },
    { nom: 'Fichiers', chemin: `${b}/fichiers`, groupe: 'preparation' },
    { nom: 'Budget et partenaires', chemin: `${b}/moyens`, groupe: 'preparation', si: pilote.value },
  ]
  return toutes.filter(r => r.si !== false)
})

const chemin = computed(() => route.path.toLowerCase())
function actif(r: Rubrique): boolean {
  const ici = r.chemin.toLowerCase()
  if (r.chemin === base.value) return chemin.value === ici
  return chemin.value.startsWith(ici) || (!!r.aussi && chemin.value.endsWith(r.aussi))
}

const groupeActif = computed<Groupe>(() => rubriques.value.find(r => actif(r))?.groupe ?? 'suivi')
const groupes = computed(() => ORDRE.value
  .map(cle => ({ cle, nom: NOMS[cle], rubriques: rubriques.value.filter(r => r.groupe === cle) }))
  .filter(g => g.rubriques.length))
// Sur une page de détail de la Programmation, un fil de retour remplace le sous-menu.
const detailProgrammation = computed(() => {
  if (groupeActif.value !== 'programmation') return null
  const r = rubriques.value.find(x => actif(x))
  return r && r.chemin !== `${base.value}/programmation` ? r : null
})
// Pas de sous-menu pour la Programmation : sa page rassemble tout.
const sousRubriques = computed(() => groupeActif.value === 'programmation'
  ? []
  : groupes.value.find(g => g.cle === groupeActif.value)?.rubriques ?? [])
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
      <p v-if="detailProgrammation" class="fil-retour">
        <NuxtLink :to="`${base}/programmation`">← Programmation</NuxtLink> · {{ detailProgrammation.nom }}
      </p>
      <nav v-if="sousRubriques.length > 1" class="onglets" aria-label="Rubriques">
        <NuxtLink v-for="r in sousRubriques" :key="r.chemin" :to="r.chemin" :class="{ actif: actif(r) }">{{ r.nom }}</NuxtLink>
      </nav>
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
.onglets { margin-bottom: 16px; }
.fil-retour { margin: 0 0 14px; font-weight: 600; }
</style>
