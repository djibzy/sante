<script setup lang="ts">
// La page d'une campagne : ce qu'elle veut changer, puis ses missions, rangées par famille (sur le
// terrain, en ligne) et par type.
const route = useRoute()
const { appeler } = useApiCampagnes()
const { catalogue, erreur, charger, benevole, partenaire, moi, utilisateur } = useCatalogue()
const reference = computed(() => String(route.params.reference).toUpperCase())
const campagne = computed(() => catalogue.value?.campagnes.find(c => c.reference === reference.value) ?? null)
useSeoMeta({ title: () => campagne.value?.nom ?? 'Campagne' })

const siennes = computed(() => (catalogue.value?.missions ?? []).filter(m => m.campagne === reference.value))
const passees = computed(() => siennes.value.filter(m => m.etat === 'passee'))
const familles = computed(() => {
  const types = (catalogue.value?.types ?? [])
    .map(t => ({ ...t, missions: siennes.value.filter(m => m.type === t.cle && m.etat !== 'passee') }))
    .filter(t => t.missions.length)
  return [...new Set(types.map(t => t.famille))].map(f => ({ cle: f, nom: types.find(t => t.famille === f)!.libelle_famille, types: types.filter(t => t.famille === f) }))
})
const { evenements } = useEvenements()
const rendezVous = computed(() => (evenements.value ?? []).filter(e => e.campagne === reference.value && aVenir(e)))
await useApercu('campagne', reference.value)

const demande = computed(() => `/demande?profil=benevole&campagne=${reference.value}`)

const envoi = ref(false)
const refus = ref('')
async function rejoindre() {
  refus.value = ''
  envoi.value = true
  try {
    await appeler(`/api/v1/espace-benevole/campagnes/${reference.value}/inscription`, { method: 'POST' })
    await charger()
  } catch (e) {
    refus.value = messageApi(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <div>
    <div v-if="campagne" class="bandeau" :style="campagne.couleur ? { '--campagne': campagne.couleur } : undefined">
      <ImageScene :scene="sceneDeCampagne(campagne.mode)" :couleur="campagne.couleur" class="fond" />
      <div class="conteneur dedans">
        <span class="pastille" :class="campagne.etat === 'en_cours' ? 'pastille-succes' : 'pastille-accent'">{{ etatCampagne(campagne) }}</span>
        <h1>{{ campagne.nom }}</h1>
        <p>{{ campagne.slogan || campagne.theme }}</p>
      </div>
    </div>
    <div class="conteneur">
      <p class="retour"><NuxtLink to="/decouvrir">← Toutes les campagnes</NuxtLink></p>
      <div v-if="erreur" class="alerte alerte-erreur" role="alert">{{ erreur }}</div>
      <p v-if="!catalogue && !erreur" class="aide" role="status">Chargement…</p>
      <div v-else-if="catalogue && !campagne" class="carte">
        <h1>Campagne introuvable</h1>
        <p>Elle est terminée, ou elle n'est pas annoncée.</p>
      </div>
      <div v-else-if="campagne" class="corps">
        <aside class="carte cote" aria-label="Participer">
          <dl>
            <div><dt>Organisée par</dt><dd>{{ campagne.organisateur }}</dd></div>
            <div><dt>Dates</dt><dd>{{ periode(campagne.debut_le, campagne.fin_le) }}</dd></div>
            <div v-if="campagne.commune || campagne.region"><dt>Où</dt><dd>{{ [campagne.commune, campagne.region].filter(Boolean).join(', ') }}</dd></div>
            <div v-if="campagne.langues"><dt>Langues</dt><dd>{{ campagne.langues }}</dd></div>
          </dl>
          <p v-if="campagne.rejointe" class="inscrit">✓ Vous participez à cette campagne</p>
          <button v-else-if="benevole && campagne.recrute" type="button" class="bouton bouton-large" :disabled="envoi" @click="rejoindre">Je rejoins la campagne</button>
          <NuxtLink v-else-if="!moi?.role && campagne.recrute" :to="utilisateur ? demande : { path: '/inscription', query: { retour: demande } }" class="bouton bouton-large">Je rejoins la campagne</NuxtLink>
          <p v-else-if="partenaire" class="aide">Choisissez une mission pour y prendre part avec votre structure.</p>
          <p v-if="refus" class="alerte alerte-erreur" role="alert">{{ refus }}</p>
          <!-- Sans recrutement ouvert, un visiteur ne trouverait pas la campagne : son lien ne se partage pas. -->
          <div v-if="campagne.recrute" class="partager"><ChartePartager :titre="campagne.nom" :detail="campagne.slogan || campagne.theme" libelle="Partager la campagne" class="bouton-large" /></div>
        </aside>
        <div>
          <section v-if="campagne.objectif">
            <h2>L'objectif</h2>
            <p>{{ campagne.objectif }}</p>
          </section>
          <h2>Les missions</h2>
          <p v-if="!familles.length" class="aide">Pas encore de mission annoncée.</p>
          <section v-for="f in familles" :key="f.cle" class="famille">
            <h3>{{ f.nom }}</h3>
            <div v-for="t in f.types" :key="t.cle" class="un-type">
              <p class="titre-type"><EtiquetteType :type="t.cle" :nom="t.libelle" /> <span class="aide">{{ TYPES_MISSION[t.cle].aide }}</span></p>
              <div class="cartes-images">
                <CarteMission v-for="m in t.missions" :key="m.id" :mission="m" niveau="h4" dans-campagne />
              </div>
            </div>
          </section>
          <section v-if="rendezVous.length" class="famille">
            <h3>Webinaires, exposés, lives</h3>
            <div class="cartes-images"><CarteEvenement v-for="e in rendezVous" :key="e.id" :evenement="e" niveau="h4" dans-campagne /></div>
          </section>
          <p v-if="passees.length"><NuxtLink :to="{ path: '/missions', query: { campagne: reference, etat: 'passee' } }">Voir les missions terminées ({{ passees.length }})</NuxtLink></p>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.bandeau { position: relative; overflow: hidden; margin-top: -16px; background: var(--banco); }
.fond { position: absolute; inset: 0; width: 100%; height: 100%; aspect-ratio: auto; opacity: 0.62; }
.bandeau::after { content: ''; position: absolute; inset: 0; background: linear-gradient(90deg, rgba(29, 26, 23, 0.82), rgba(29, 26, 23, 0.3)); }
.dedans { position: relative; z-index: 1; padding-block: 30px; color: #fff; }
.dedans h1 { margin: 8px 0 4px; font-size: clamp(1.5rem, 4vw, 2.2rem); }
.dedans p { margin: 0; }
.retour { margin: 6px 0 10px; }
.retour a { display: inline-flex; align-items: center; min-height: 44px; font-size: 0.9rem; }
.corps { display: grid; gap: 20px; }
.corps h2 { margin: 0 0 6px; font-size: 1.25rem; }
.cote { align-self: start; }
.cote dl { display: grid; gap: 8px; margin: 0 0 14px; }
.cote dt { color: var(--texte-doux); font-size: 0.82rem; }
.cote dd { margin: 0; font-weight: 600; }
.cote p { margin: 0; }
.partager { margin-top: 10px; }
.inscrit { color: var(--succes); font-weight: 650; }
.famille h3 { margin: 14px 0 8px; padding-bottom: 6px; border-bottom: 1px solid var(--bordure); font-size: 1.12rem; }
.titre-type { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; margin: 0 0 8px; }
.corps .cartes-images { grid-template-columns: repeat(auto-fill, minmax(min(100%, 250px), 1fr)); }
@media (min-width: 720px) { .bandeau { margin-top: -24px; } .dedans { padding-block: 48px; } }
@media (min-width: 900px) { .corps { grid-template-columns: minmax(0, 1fr) 290px; gap: 30px; } .cote { order: 2; position: sticky; top: 84px; } }
</style>
