<script setup lang="ts">
import type { NaturePartenariat } from '~/types/campagnes'

// La fiche d'une mission : ce que l'on y fait, quand et où, et le geste pour s'inscrire. Un
// bénévole s'inscrit d'un geste (et choisit ses réseaux pour une publication) ; un partenaire
// propose d'y prendre part ; un visiteur crée d'abord son espace.
const route = useRoute()
const { appeler } = useApiCampagnes()
const { catalogue, erreur, charger, benevole, partenaire, moi, utilisateur } = useCatalogue()
const mission = computed(() => catalogue.value?.missions.find(m => m.id === route.params.id) ?? null)
const campagne = computed(() => catalogue.value?.campagnes.find(c => c.reference === mission.value?.campagne) ?? null)
const autres = computed(() => (catalogue.value?.missions ?? [])
  .filter(m => m.campagne === mission.value?.campagne && m.id !== mission.value?.id && m.etat !== 'passee').slice(0, 3))
useSeoMeta({ title: () => mission.value?.titre ?? 'Mission' })

await useApercu('mission', String(route.params.id))

const demande = computed(() => `/demande?profil=benevole&campagne=${mission.value?.campagne ?? ''}`)
const envoi = ref(false)
const refus = ref('')
const offres = ref<string[]>([])
const plein = computed(() => offres.value.length >= (mission.value?.max_choix ?? 1))
watch(mission, (m) => { if (m?.offres.length === 1) offres.value = [m.offres[0]!.id] }, { immediate: true })

async function envoyer(geste: () => Promise<unknown>) {
  refus.value = ''
  envoi.value = true
  try {
    await geste()
    await charger()
  } catch (e) {
    refus.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}

const inscrire = () => envoyer(async () => {
  const m = mission.value!
  if (m.type !== 'publication') return appeler(`/api/v1/espace-benevole/activites/${m.id}/participation`, { method: 'POST' })
  if (!campagne.value?.rejointe) await appeler(`/api/v1/espace-benevole/campagnes/${m.campagne}/inscription`, { method: 'POST' })
  return appeler('/api/v1/espace-benevole/digital/choix', { method: 'POST', body: { plan_id: m.id, offres: offres.value } })
})

const apport = reactive({ nature: 'materiel' as NaturePartenariat, apport: '' })
const proposer = () => envoyer(() => appeler('/api/v1/espace-partenaire/participations', { method: 'POST', body: { activite_id: mission.value!.id, ...apport } }))
</script>

<template>
  <div class="conteneur">
    <p class="retour"><NuxtLink to="/missions">← Toutes les missions</NuxtLink></p>
    <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
    <p v-if="!catalogue && !erreur" class="aide" role="status">Chargement…</p>
    <div v-else-if="catalogue && !mission" class="carte">
      <h1>Mission introuvable</h1>
      <p>Elle est terminée, ou elle n'est pas annoncée.</p>
    </div>
    <template v-else-if="mission">
      <div class="corps">
        <div>
          <div class="visuel">
            <ImageScene :scene="sceneDeMission(mission.titre, mission.libelle_type)" :couleur="mission.couleur" />
            <EtiquetteType :type="mission.type" :nom="mission.libelle_type" class="etiquette" />
          </div>
          <h1>{{ mission.titre }}</h1>
          <p>Campagne <NuxtLink :to="`/decouvrir/${mission.campagne}`">{{ mission.nom_campagne }}</NuxtLink>, par {{ mission.organisateur }}</p>
        </div>
        <aside class="carte cote" aria-label="S'inscrire">
          <dl>
            <div><dt>{{ mission.type === 'creation' ? 'À remettre' : 'Quand' }}</dt><dd>{{ mission.fin && mission.fin !== mission.jour ? `Du ${jourLong(mission.jour)} au ${jourLong(mission.fin)}` : jourLong(mission.jour) }} {{ creneau(mission.heure_debut, mission.heure_fin) }}</dd></div>
            <div><dt>Où</dt><dd>{{ ouMission(mission) }}</dd></div>
            <div v-if="mission.referent"><dt>Avec</dt><dd>{{ mission.referent }}</dd></div>
            <div v-if="mission.langues"><dt>Langues</dt><dd>{{ mission.langues }}</dd></div>
          </dl>
          <p class="etat" :class="mission.etat">{{ etatMission(mission) }}</p>

          <template v-if="mission.inscrit">
            <p class="inscrit" role="status">✓ Inscription confirmée</p>
            <NuxtLink to="/benevole/aujourdhui" class="bouton bouton-large">Voir mes missions</NuxtLink>
          </template>
          <template v-else-if="mission.etat === 'ouverte' && benevole">
            <fieldset v-if="mission.offres.length > 1">
              <legend>Où publierez-vous ?</legend>
              <label v-for="o in mission.offres" :key="o.id" class="reseau">
                <input v-model="offres" type="checkbox" :value="o.id" :disabled="plein && !offres.includes(o.id)"> {{ o.nom_reseau }} <span class="aide">{{ o.nom_format }}</span>
              </label>
              <p v-if="plein" class="aide">{{ mission.max_choix }} choix au plus.</p>
            </fieldset>
            <button type="button" class="bouton bouton-large" :disabled="envoi || (mission.type === 'publication' && !offres.length)" @click="inscrire">Je m'inscris</button>
          </template>
          <template v-else-if="partenaire">
            <p v-if="mission.proposition" class="inscrit" role="status">{{ mission.proposition === 'acceptee' ? '✓ Votre structure y prend part' : 'Votre proposition est envoyée. La direction vous répondra.' }}</p>
            <form v-else-if="mission.type !== 'publication' && mission.etat !== 'passee'" @submit.prevent="proposer">
              <ChampsApport v-model:nature="apport.nature" v-model:apport="apport.apport" />
              <button type="submit" class="bouton bouton-large" :disabled="envoi">Nous voulons y prendre part</button>
            </form>
            <NuxtLink v-else-if="mission.type === 'publication' && campagne?.rejointe" :to="`/partenaire/publier?campagne=${mission.campagne}`" class="bouton bouton-secondaire bouton-large">Publier sur ma chaîne</NuxtLink>
          </template>
          <template v-else-if="mission.etat !== 'passee' && !moi?.role">
            <NuxtLink :to="utilisateur ? demande : { path: '/inscription', query: { retour: demande } }" class="bouton bouton-large">Je m'inscris</NuxtLink>
            <p v-if="!utilisateur" class="aide">Déjà un espace ? <NuxtLink :to="{ path: '/connexion', query: { retour: route.fullPath } }">Se connecter</NuxtLink></p>
          </template>
          <p v-if="refus" class="alerte alerte-erreur" role="alert">{{ refus }}</p>
          <!-- Ni le lieu ni le référent : un visiteur sans compte ne les voit pas. -->
          <ChartePartager v-if="campagne?.recrute && mission.etat !== 'passee'" :titre="mission.titre" :detail="`Mission bénévole, ${jourLong(mission.jour)}, campagne ${mission.nom_campagne}`" libelle="Partager la mission" class="bouton-large" />
        </aside>
        <div class="texte">
          <template v-if="mission.description">
            <h2>Ce que vous ferez</h2>
            <p class="description">{{ mission.description }}</p>
          </template>
          <template v-if="campagne?.objectif">
            <h2>Pourquoi</h2>
            <p>{{ campagne.objectif }}</p>
          </template>
        </div>
      </div>
      <section v-if="autres.length">
        <h2>Dans la même campagne</h2>
        <div class="cartes-images"><CarteMission v-for="m in autres" :key="m.id" :mission="m" niveau="h3" /></div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.retour { margin: 0 0 8px; }
.retour a { display: inline-flex; align-items: center; min-height: 44px; font-size: 0.9rem; }
.corps { display: grid; gap: 16px; }
.visuel { position: relative; margin-bottom: 14px; }
.visuel .image-scene { border-radius: var(--rayon); aspect-ratio: 400 / 190; }
.visuel .etiquette { position: absolute; left: 14px; bottom: 14px; }
h1 { margin-bottom: 4px; font-size: clamp(1.4rem, 3.6vw, 1.9rem); }
h2 { margin: 0 0 6px; font-size: 1.2rem; }
.corps p { margin: 0 0 12px; }
.description { white-space: pre-line; }
.cote { align-self: start; }
.cote dl { display: grid; gap: 8px; margin: 0 0 12px; }
.cote dt { color: var(--texte-doux); font-size: 0.82rem; }
.cote dd { margin: 0; font-weight: 600; overflow-wrap: anywhere; }
.cote p { margin: 0 0 10px; }
.cote .aide { margin: 10px 0 0; text-align: center; }
.etat { font-weight: 650; color: var(--texte-doux); }
.etat.ouverte, .inscrit { color: var(--succes); font-weight: 650; }
.reseau { display: flex; align-items: center; gap: 8px; min-height: 40px; }
.reseau input { width: 19px; height: 19px; margin: 0; accent-color: var(--primaire); }
.reseau .aide { margin: 0; }
@media (min-width: 900px) {
  .corps { grid-template-columns: minmax(0, 1fr) 310px; column-gap: 30px; }
  .cote { grid-column: 2; grid-row: 1 / 3; position: sticky; top: 84px; }
}
</style>
