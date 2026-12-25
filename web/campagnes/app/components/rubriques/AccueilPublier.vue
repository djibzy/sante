<script setup lang="ts">
import type { Plan, TableauDigital } from '~/types/campagnes'

// L'espace Publications : le formulaire d'abord, prêt à remplir (le kit, le message, les réseaux), puis ce qui
// est ouvert, programmé ou à reprendre. Le calendrier complet et les cibles sont une rubrique.
const { reference, campagne, chargerCampagne } = useCampagne()
useSeoMeta({ title: 'Publications' })
const { appeler } = useApiCampagnes()
const { quandPret, pilote } = useMoi()
const tableau = ref<TableauDigital | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)

const digital = computed(() => campagne.value?.mode !== 'physique')

async function charger() {
  if (!digital.value) return
  try {
    tableau.value = await appeler<TableauDigital>(`/api/v1/campagnes/${reference.value}/digital`)
  } catch (e) {
    erreur.value = messageApi(e)
  }
}

/** Supprimer une mission programmée, ouverte ou à reprendre : le serveur refuse si des bénévoles l'ont déjà choisie. */
async function supprimer(p: Plan) {
  erreur.value = message.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/plans-digitaux/${p.id}`, { method: 'DELETE' })
    message.value = `« ${titre(p)} » supprimée.`
    await charger()
  } catch (e) {
    erreur.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}
const modifiable = computed(() => pilote.value && campagne.value?.ouverte)

const plans = computed<Plan[]>(() => tableau.value?.plans ?? [])
const ouvertes = computed(() => plans.value.filter(p => p.etat === 'ouvert'))
const enAttente = computed(() => plans.value.filter(p => p.etat === 'a_valider'))
const brouillons = computed(() => plans.value.filter(p => p.etat === 'brouillon'))

/** Les missions programmées, rangées par jour d'ouverture, de la plus proche à la plus lointaine. */
const aVenir = computed(() => {
  const jours = new Map<string, Plan[]>()
  const programmees = plans.value
    .filter(p => p.etat === 'programme')
    .sort((a, b) => (a.ouvre_le ?? a.jour).localeCompare(b.ouvre_le ?? b.jour))
  for (const p of programmees) {
    const jour = (p.ouvre_le ?? p.jour).slice(0, 10)
    jours.set(jour, [...(jours.get(jour) ?? []), p])
  }
  return [...jours.entries()].map(([jour, liste]) => ({ jour, liste }))
})

/** L'heure de Bamako (UTC), « 08 h 00 ». */
const heure = (iso: string | null) => iso ? new Date(iso).toISOString().slice(11, 16).replace(':', ' h ') : ''
const titre = (p: Plan) => p.offres[0]?.titre ?? 'Mission'
const reseaux = (p: Plan) => [...new Set(p.offres.map(o => o.nom_reseau))].join(' · ')

const derniersReseaux = computed(() => {
  const derniere = [...plans.value].reverse().find(p => p.statut !== 'brouillon')
  return derniere?.offres.map(o => `${o.reseau}|${o.format}`) ?? []
})
const nombreAVenir = computed(() => aVenir.value.reduce((n, j) => n + j.liste.length, 0))

quandPret(async () => {
  await chargerCampagne()
  await charger()
}, COORDINATION)
</script>

<template>
  <div class="rubrique">
    <AccesRole :roles="COORDINATION">
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <template v-if="digital && tableau">
        <template v-if="pilote && campagne?.ouverte">
          <div id="publier" class="entete-page">
            <h2>Nouvelle publication</h2>
            <a v-if="ouvertes.length || nombreAVenir" href="#prevu" class="vers-prevu">{{ ouvertes.length }} ouverte{{ ouvertes.length > 1 ? 's' : '' }}, {{ nombreAVenir }} programmée{{ nombreAVenir > 1 ? 's' : '' }} ↓</a>
          </div>
          <FormulairePublication
            :reference="reference" :debut="campagne.debut_le" :fin="campagne.fin_le"
            :relecture="campagne.relecture_clinique_requise" :textes="tableau.contenus_valides ?? []"
            :reseaux-par-defaut="derniersReseaux" :mot-diese="campagne.identite.mot_diese" @publiee="charger"
          />
        </template>
        <p v-else-if="campagne && !campagne.ouverte" class="alerte alerte-info" role="note">Cette campagne est clôturée : plus de nouvelle mission.</p>

        <ATraiter espace="publications" class="attente" />
        <RubriquesEspace espace="publications" />
        <div id="prevu" class="entete-page prevu">
          <h2>Ce qui est prévu</h2>
        </div>
        <section class="bloc" aria-labelledby="titre-ouvertes">
          <h3 id="titre-ouvertes">Ouvertes maintenant</h3>
          <p v-if="!ouvertes.length" class="aide">Aucune mission ouverte en ce moment.</p>
          <ul v-else class="liste">
            <li v-for="p in ouvertes" :key="p.id" class="carte ligne">
              <span class="moment">{{ estAujourdHui(p.fermeture) ? `jusqu'à ${heure(p.fermeture)}` : p.fin ? `jusqu'au ${jourLong(p.fin)}` : 'aujourd\'hui' }}</span>
              <span class="quoi"><strong>{{ titre(p) }}</strong><span class="aide">{{ reseaux(p) }}</span></span>
              <span v-if="modifiable" class="actions"><BoutonSupprimer :envoi="envoi" question="Supprimer cette mission ouverte ?" @confirmer="supprimer(p)" /></span>
            </li>
          </ul>
        </section>

        <section class="bloc" aria-labelledby="titre-avenir">
          <h3 id="titre-avenir">Programmées</h3>
          <p v-if="!aVenir.length" class="aide">Rien n'est programmé. « Nouvelle publication » prépare une mission qui s'ouvrira seule au jour et à l'heure choisis.</p>
          <div v-for="j in aVenir" :key="j.jour" class="jour">
            <h4>{{ jourLong(j.jour) }}</h4>
            <ul class="liste">
              <li v-for="p in j.liste" :key="p.id" class="carte ligne">
                <span class="moment">{{ heure(p.ouvre_le) || 'dans la journée' }}</span>
                <span class="quoi"><strong>{{ titre(p) }}</strong><span class="aide">{{ reseaux(p) }}<template v-if="p.fin"> · ouverte jusqu'au {{ jourLong(p.fin) }}</template></span></span>
              <span v-if="modifiable" class="actions"><BoutonSupprimer :envoi="envoi" question="Supprimer cette programmation ?" @confirmer="supprimer(p)" /></span>
              </li>
            </ul>
          </div>
        </section>

        <section v-if="enAttente.length || brouillons.length" class="bloc" aria-labelledby="titre-attente">
          <h3 id="titre-attente">À reprendre</h3>
          <ul class="liste">
            <li v-for="p in [...enAttente, ...brouillons]" :key="p.id" class="carte ligne">
              <span class="pastille" :class="p.etat === 'a_valider' ? 'pastille-accent' : 'pastille-attente'">{{ p.libelle_etat }}</span>
              <span class="quoi"><strong>{{ titre(p) }}</strong><span class="aide">{{ jourLong(p.jour) }} · {{ p.libelle_auteur }}</span></span>
              <span v-if="modifiable" class="actions"><BoutonSupprimer :envoi="envoi" question="Supprimer cette mission ?" @confirmer="supprimer(p)" /></span>
            </li>
          </ul>
          <p class="aide"><NuxtLink :to="adresseRubrique(reference, 'calendrier')">Ouvrir le calendrier</NuxtLink> pour accorder, modifier ou publier.</p>
        </section>
      </template>

      <p v-if="campagne && !digital" class="alerte alerte-info" role="note">Cette campagne est de terrain seulement : elle n'a pas de publications.</p>
      <p v-if="!tableau && !erreur && digital" class="aide" role="status">Chargement…</p>
    </AccesRole>
  </div>
</template>

<style scoped>
h2 { margin: 0; font-size: 1.25rem; }
.attente { margin-top: 24px; }
.vers-prevu { font-weight: 600; }
.prevu { margin-top: 28px; scroll-margin-top: 80px; }
.bloc { margin-bottom: 20px; }
.bloc h3 { margin: 0 0 8px; }
.jour h4 { margin: 10px 0 6px; font-size: 1rem; }
.liste, .ligne { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; padding: 10px 12px; margin: 0; }
.moment { flex: none; min-width: 6.5em; font-weight: 700; }
.quoi { display: grid; min-width: 0; flex: 1; }
.actions { flex: none; display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 6px; }
.quoi .aide { margin: 0; }
</style>
