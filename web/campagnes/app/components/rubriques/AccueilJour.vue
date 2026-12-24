<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'
import type { BenevoleDuJour, PointDuJour, PublicationsDuJour, TableauDuJour } from '~/types/campagnes'

// Aujourd'hui : ce qui attend l'équipe, chaque ligne avec le bouton qui la règle ; où en sont les
// bénévoles ; ce qui vient. Le détail est un geste plus loin, jamais sur cet écran.
const { reference, campagne, chargerCampagne } = useCampagne()
useSeoMeta({ title: () => campagne.value?.nom ?? 'Campagne' })
const { appeler } = useApiCampagnes()
const { quandPret, pilote, moi } = useMoi()
const tableau = ref<TableauDuJour | null>(null)
const jour = ref<PublicationsDuJour | null>(null)
const point = ref<PointDuJour | null>(null)
const erreur = ref('')
const digital = computed(() => campagne.value?.mode !== 'physique')

async function charger() {
  const base = `/api/v1/campagnes/${reference.value}`
  try {
    [tableau.value, jour.value, point.value] = await Promise.all([
      appeler<TableauDuJour>(`${base}/tableau-du-jour`),
      digital.value ? appeler<PublicationsDuJour>(`${base}/publications-du-jour`) : null,
      pilote.value ? appeler<PointDuJour>(`${base}/pilotage`) : null,
    ])
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

/** « 18:00 », à l'heure du Mali (UTC). */
const heure = (iso: string | null) => (iso ? new Date(iso).toISOString().slice(11, 16) : '')
const pluriel = (n: number, un: string, plusieurs = `${un}s`) => `${n} ${n > 1 ? plusieurs : un}`
// Deux titres suffisent pour s'y retrouver ; la page liée montre le reste.
const citer = (titres: string[], total = titres.length) =>
  titres.slice(0, 2).join(' ; ') + (total > 2 ? ` ; et ${pluriel(total - 2, 'autre')}` : '')

interface Tache { n: number; texte: string; detail?: string; lien: RouteLocationRaw; action: string }
const taches = computed<Tache[]>(() => {
  const t = tableau.value
  if (!t) return []
  const p = point.value
  const vers = (r: Rubrique, query = {}) => adresseRubrique(reference.value, r, query)
  const { digital: d, terrain, benevoles } = t
  const liste: Tache[] = [
    // Seul qui gère les accès peut répondre à une demande : personne d'autre ne la voit ici.
    { n: moi.value?.gere_les_acces ? t.demandes : 0, texte: pluriel(t.demandes, 'personne veut devenir bénévole', 'personnes veulent devenir bénévoles'), lien: `/acces?onglet=demandes&campagne=${reference.value}`, action: 'Répondre' },
    { n: d.jours_sans_plan.length, texte: `${pluriel(d.jours_sans_plan.length, 'jour')} sans publication prévue cette semaine`, lien: adressePage(reference.value, 'publier'), action: pilote.value ? 'Programmer' : 'Voir' },
    { n: d.preuves_manquantes, texte: `${pluriel(d.preuves_manquantes, 'publication')} sans preuve depuis 7 jours`, detail: pluriel(d.benevoles_sans_preuve, 'bénévole'), lien: vers('niveaux', { tri: 'relancer' }), action: 'Relancer' },
    { n: d.preuves_manquantes ? 0 : benevoles.a_relancer, texte: `${pluriel(benevoles.a_relancer, 'bénévole')} à relancer`, lien: vers('niveaux', { tri: 'relancer' }), action: 'Relancer' },
    { n: terrain.presences_a_noter, texte: `Présences à noter pour ${pluriel(terrain.presences_a_noter, 'activité passée', 'activités passées')}`, lien: vers('presences'), action: 'Noter' },
  ]
  if (p) {
    liste.push(
      { n: p.signalements, texte: pluriel(p.signalements, 'signalement à traiter', 'signalements à traiter'), lien: vers('signalements'), action: 'Traiter' },
      { n: p.activites.sans_autorisation.length, texte: pluriel(p.activites.sans_autorisation.length, 'lieu sans autorisation', 'lieux sans autorisation'), detail: citer(p.activites.sans_autorisation.map(a => a.titre)), lien: vers('activites'), action: 'Ouvrir' },
      { n: p.activites.a_preparer.length, texte: pluriel(p.activites.a_preparer.length, 'activité à préparer sous 7 jours', 'activités à préparer sous 7 jours'), detail: citer(p.activites.a_preparer.map(a => a.titre)), lien: vers('activites'), action: 'Préparer' },
      { n: p.contenus.en_retard, texte: pluriel(p.contenus.en_retard, 'texte prévu et pas encore diffusé', 'textes prévus et pas encore diffusés'), lien: vers('textes'), action: 'Voir' },
      { n: p.actions.nombre_en_retard, texte: pluriel(p.actions.nombre_en_retard, 'action du plan en retard', 'actions du plan en retard'), detail: citer(p.actions.en_retard.map(a => a.titre), p.actions.nombre_en_retard), lien: vers('plan'), action: 'Mettre à jour' },
      { n: p.actions.bloquees.length, texte: pluriel(p.actions.bloquees.length, 'action bloquée', 'actions bloquées'), detail: citer(p.actions.bloquees.map(a => `${a.titre} (${a.blocage})`)), lien: vers('plan'), action: 'Débloquer' },
      { n: p.risques, texte: pluriel(p.risques, 'risque à traiter', 'risques à traiter'), lien: vers('plan'), action: 'Voir' },
      { n: p.moyens.partenaires_a_relancer, texte: pluriel(p.moyens.partenaires_a_relancer, 'partenaire à relancer', 'partenaires à relancer'), lien: vers('moyens'), action: 'Relancer' },
      { n: p.moyens.contreparties_dues, texte: pluriel(p.moyens.contreparties_dues, 'contrepartie due à un partenaire', 'contreparties dues à des partenaires'), lien: vers('moyens'), action: 'Voir' },
      { n: p.moyens.postes_depasses, texte: pluriel(p.moyens.postes_depasses, 'poste du budget dépassé', 'postes du budget dépassés'), lien: vers('moyens'), action: 'Voir' },
    )
  }
  return liste.filter(l => l.n > 0)
})
// Un téléphone montre les plus urgentes ; les autres sur demande.
const AU_PLUS = 5
const tout = ref(false)
const affichees = computed(() => tout.value ? taches.value : taches.value.slice(0, AU_PLUS))
const aValider = ref(0) // ce que montre « À valider », au-dessus

const enPreparation = computed(() => ['brouillon', 'pret'].includes(campagne.value?.cycle ?? ''))
const aRelancer = computed<BenevoleDuJour[]>(() => (jour.value?.benevoles ?? []).filter(b => b.etat !== 'publie'))
const plan = computed(() => tableau.value?.digital.plan_du_jour ?? null)
const programmes = computed(() => tableau.value?.digital.programmes ?? [])

quandPret(async () => {
  await chargerCampagne()
  await charger()
}, COORDINATION)
</script>

<template>
  <div class="rubrique">
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!tableau && !erreur" class="aide" role="status">Chargement…</p>

    <template v-if="tableau && campagne">
      <p v-if="tableau.campagne.en_pause" class="alerte alerte-info" role="note">
        La campagne est en pause : aucun bénévole ne prend de nouvelle mission et aucun rappel ne part.
      </p>
      <p v-else-if="enPreparation" class="alerte alerte-info" role="note">
        Rien n'est encore proposé aux bénévoles.
        <NuxtLink :to="adressePage(reference, 'preparation')">Terminer la préparation et lancer la campagne</NuxtLink>
      </p>

      <NuxtLink v-if="pilote && digital && campagne.ouverte" :to="adressePage(reference, 'publier')" class="bouton principal">Nouvelle publication</NuxtLink>

      <ListeAValider v-if="pilote" :campagne="campagne" :reference="reference" @change="charger" @compte="aValider = $event" />

      <section aria-labelledby="titre-a-faire">
        <h2 id="titre-a-faire">À faire</h2>
        <p v-if="!taches.length" class="carte" role="status">{{ aValider ? 'Rien d\'autre n\'attend.' : 'Rien n\'attend : tout est à jour.' }}</p>
        <ul v-else class="taches">
          <li v-for="t in affichees" :key="t.texte" class="carte">
            <span><strong>{{ t.texte }}</strong><span v-if="t.detail" class="aide">{{ t.detail }}</span></span>
            <NuxtLink :to="t.lien" class="bouton bouton-secondaire bouton-petit" :aria-label="`${t.action} : ${t.texte}`">{{ t.action }}</NuxtLink>
          </li>
        </ul>
        <button v-if="taches.length > AU_PLUS" type="button" class="bouton bouton-discret" :aria-expanded="tout" @click="tout = !tout">
          {{ tout ? 'Montrer moins' : `Voir les ${taches.length - AU_PLUS} autres` }}
        </button>
      </section>

      <section v-if="digital && jour" aria-labelledby="titre-benevoles">
        <h2 id="titre-benevoles">Chez les bénévoles</h2>
        <div class="carte fiche">
          <p v-if="plan">
            Publication du jour : <strong>{{ plan.libelle_etat }}</strong>
            <template v-if="plan.etat === 'programme'"> (ouvre à {{ heure(plan.ouvre_le) }})</template>
            <template v-else-if="plan.etat === 'ouvert' && estAujourdHui(plan.fermeture)"> jusqu'à {{ heure(plan.fermeture) }}</template>
          </p>
          <p v-else>Aucune publication prévue aujourd'hui.</p>
          <dl v-if="jour.plan_publie" class="etats">
            <div class="fait"><dt>ont publié</dt><dd>{{ jour.publie }}</dd></div>
            <div><dt>ont choisi</dt><dd>{{ jour.choisi }}</dd></div>
            <div><dt>n'ont rien pris</dt><dd>{{ jour.rien }}</dd></div>
          </dl>
          <div class="boutons">
            <NuxtLink :to="adressePage(reference, 'equipe')" class="bouton bouton-secondaire bouton-petit">{{ jour.plan_publie && aRelancer.length ? `Relancer (${aRelancer.length})` : 'Voir l\'équipe' }}</NuxtLink>
            <NuxtLink v-if="pilote" :to="`/benevole/aujourdhui?apercu=${reference}`" class="bouton bouton-discret">Voir comme un bénévole</NuxtLink>
          </div>
        </div>
      </section>

      <details v-if="programmes.length || tableau.terrain.activites.length" class="carte venir">
        <summary>À venir</summary>
        <ul>
          <li v-for="p in programmes" :key="p.id">{{ jourLong(p.jour) }} à {{ heure(p.ouvre_le) }} · publication programmée</li>
          <li v-for="a in tableau.terrain.activites" :key="a.id">
            {{ jourLong(a.jour) }}<template v-if="a.heure_debut"> à {{ a.heure_debut.slice(0, 5) }}</template> · {{ a.titre }}<template v-if="a.lieu">, {{ a.lieu }}</template>
            · <span :class="{ manque: !a.benevoles }">{{ pluriel(a.benevoles, 'bénévole') }}</span>
          </li>
        </ul>
      </details>

      <nav v-if="pilote" class="aussi" aria-label="Autres écrans du jour">
        <NuxtLink v-if="digital && campagne.ouverte" :to="adresseRubrique(reference, 'journee')">Envoyer un texte déjà prêt</NuxtLink>
        <NuxtLink v-if="digital" :to="adresseRubrique(reference, 'releves')">Chiffres déclarés</NuxtLink>
        <NuxtLink :to="adresseRubrique(reference, 'signalements')">Signalements</NuxtLink>
      </nav>
    </template>
  </div>
</template>

<style scoped>
.rubrique { display: grid; gap: 16px; align-content: start; }
.rubrique > * { margin: 0; min-width: 0; }
h2 { margin: 0 0 8px; font-size: 1.25rem; }
.principal { justify-self: stretch; min-height: 54px; font-size: 1.1rem; }
@media (min-width: 700px) { .principal { justify-self: start; } }
.taches { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.taches li { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 12px; }
.taches li > span { display: grid; min-width: 0; }
.taches .bouton { flex: none; }
.etats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin: 4px 0 8px; }
.etats div { display: flex; flex-direction: column-reverse; padding: 8px 10px; border-radius: 12px; background: var(--fond-doux); }
.etats dt { font-size: 0.85rem; color: var(--texte-doux); }
.etats dd { margin: 0; font-family: var(--police-titres); font-size: 1.6rem; line-height: 1.1; }
.etats .fait dd { color: var(--succes); }
.venir summary { cursor: pointer; font-weight: 700; min-height: 28px; }
.venir ul { margin: 8px 0 0; padding-left: 1.2em; display: grid; gap: 6px; }
.manque { color: var(--danger); font-weight: 600; }
.aussi { display: flex; flex-wrap: wrap; gap: 4px 18px; }
.aussi a { display: inline-flex; align-items: center; min-height: 40px; font-weight: 600; }
</style>
