<script setup lang="ts">
import type { Plan, TableauDigital } from '~/types/campagnes'

// La partie « Programmation » d'une campagne, sur une seule page, sans sous-menu : le bouton
// pour publier ou programmer, ce qui est ouvert aujourd'hui, ce qui attend (accord, brouillon),
// ce qui est programmé, jour par jour, puis les outils d'organisation (calendrier, activités,
// missions de terrain). Les pages de détail restent, on y entre depuis ici.
const { reference, campagne, chargerCampagne, erreurCampagne } = useCampagne()
useSeoMeta({ title: 'Programmation', robots: 'noindex' })
const { appeler } = useApiCampagnes()
const { quandPret, pilote } = useMoi()
const tableau = ref<TableauDigital | null>(null)
const erreur = ref('')
const message = ref('')
const envoi = ref(false)

const digital = computed(() => campagne.value?.mode !== 'physique')
const base = computed(() => `/campagnes/${reference.value}`)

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

interface Outil { nom: string; chemin: string; aide: string; si: boolean }
const outils = computed<Outil[]>(() => [
  { nom: pilote.value ? 'Lancer la journée' : 'Publications du jour', chemin: `${base.value}/aujourdhui`, aide: 'Qui a publié aujourd\'hui, qui relancer.', si: digital.value },
  { nom: 'Calendrier', chemin: `${base.value}/digital`, aide: 'Toutes les missions digitales, jour par jour, et les cibles.', si: digital.value },
  { nom: 'Activités', chemin: `${base.value}/activites`, aide: 'Séances de terrain, formations et directs.', si: true },
  { nom: 'Missions', chemin: `${base.value}/missions`, aide: 'Qui fait quoi sur le terrain, et les présences.', si: true },
].filter(o => o.si))

quandPret(async () => {
  await chargerCampagne()
  await charger()
}, COORDINATION)
</script>

<template>
  <section class="conteneur">
    <AccesRole :roles="COORDINATION">
      <EnteteCampagne :campagne="campagne" :reference="reference" :erreur="erreurCampagne" />
      <div class="entete-programmation">
        <div>
          <h2>Programmation</h2>
          <p class="aide">Tout ce qui est prévu pour les bénévoles, sur une seule page.</p>
        </div>
        <NuxtLink v-if="pilote && digital && campagne?.ouverte" :to="`${base}/publier`" class="bouton">Publier ou programmer</NuxtLink>
      </div>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <div v-if="message" class="alerte alerte-succes" role="status">{{ message }}</div>

      <template v-if="digital && tableau">
        <div class="chiffres" role="list">
          <p role="listitem" class="carte chiffre"><strong>{{ ouvertes.length }}</strong> ouverte{{ ouvertes.length > 1 ? 's' : '' }} maintenant</p>
          <p role="listitem" class="carte chiffre"><strong>{{ aVenir.reduce((n, j) => n + j.liste.length, 0) }}</strong> programmée{{ aVenir.reduce((n, j) => n + j.liste.length, 0) > 1 ? 's' : '' }}</p>
          <p role="listitem" class="carte chiffre"><strong>{{ enAttente.length }}</strong> en attente d'accord</p>
          <p role="listitem" class="carte chiffre"><strong>{{ brouillons.length }}</strong> brouillon{{ brouillons.length > 1 ? 's' : '' }}</p>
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
          <p v-if="!aVenir.length" class="aide">Rien n'est programmé. « Publier ou programmer » prépare une mission qui s'ouvrira seule au jour et à l'heure choisis.</p>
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
          <p class="aide"><NuxtLink :to="`${base}/digital`">Ouvrir le calendrier</NuxtLink> pour accorder, modifier ou publier.</p>
        </section>
      </template>

      <section v-if="campagne" class="bloc" aria-labelledby="titre-outils">
        <h3 id="titre-outils">Organiser</h3>
        <ul class="outils">
          <li v-for="o in outils" :key="o.chemin">
            <NuxtLink :to="o.chemin" class="carte outil">
              <strong>{{ o.nom }}</strong>
              <span class="aide">{{ o.aide }}</span>
            </NuxtLink>
          </li>
        </ul>
      </section>
      <p v-if="!campagne && !erreurCampagne" class="aide" role="status">Chargement…</p>
    </AccesRole>
  </section>
</template>

<style scoped>
.entete-programmation { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 10px; margin-bottom: 12px; }
.entete-programmation h2 { margin: 0; }
.chiffres { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(46%, 150px), 1fr)); gap: 8px; margin: 0 0 16px; }
.chiffre { margin: 0; padding: 10px 12px; }
.chiffre strong { display: block; font-size: 1.5rem; }
.bloc { margin-bottom: 20px; }
.bloc h3 { margin: 0 0 8px; }
.jour h4 { margin: 10px 0 6px; font-size: 1rem; }
.liste, .outils { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.ligne { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; padding: 10px 12px; margin: 0; }
.moment { flex: none; min-width: 6.5em; font-weight: 700; }
.quoi { display: grid; min-width: 0; flex: 1; }
.actions { flex: none; display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 6px; }
.quoi .aide { margin: 0; }
.outils { grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); }
.outil { display: grid; gap: 2px; padding: 12px; color: var(--texte); text-decoration: none; height: 100%; }
.outil:hover strong { color: var(--primaire); text-decoration: underline; }
</style>
