<script setup lang="ts">
import type { Affiche, Evenement, RapportPublic } from '~/types/campagnes'

// La page d'accueil, comme celle d'un site : la grande image et les publications que l'équipe
// choisit (« Page d'accueil » dans la gestion), les campagnes, les missions, puis comment aider.
const { appeler } = useApiCampagnes()
const { catalogue } = useCatalogue()
const affiches = ref<Affiche[]>([])
const evenements = ref<Evenement[]>([])
const rapports = ref<RapportPublic[]>([])
// Chacun à part : ce qui manque laisse la page avec son image et ses textes d'origine.
onMounted(() => Promise.allSettled([
  appeler<Affiche[]>('/api/v1/accueil').then((r) => { affiches.value = r }),
  appeler<{ evenements: Evenement[] }>('/api/v1/evenements').then((r) => { evenements.value = r.evenements.filter(aVenir).slice(0, 3) }),
  appeler<RapportPublic[]>('/api/v1/rapports').then((r) => { rapports.value = r.slice(0, 3) }),
]))
const banniere = computed(() => affiches.value.find(a => a.genre === 'banniere') ?? null)
const publications = computed(() => affiches.value.filter(a => a.genre !== 'banniere').slice(0, 6))
const campagnes = computed(() => (catalogue.value?.campagnes ?? []).slice(0, 3))
const missions = computed(() => (catalogue.value?.missions ?? []).filter(m => m.etat === 'ouverte' || m.etat === 'a_venir').slice(0, 6))
const types = Object.entries(TYPES_MISSION).map(([cle, t]) => ({ cle, ...t }))
const NOMS: Record<string, string> = { terrain: 'Agir sur le terrain', formation: 'Se former', creation: 'Créer des contenus', publication: 'Publier', direct: 'Faire un direct' }
const vers = (profil: string) => ({ path: '/inscription', query: { retour: `/demande?profil=${profil}` } })
</script>

<template>
  <div>
    <section class="hero">
      <ImageAffiche v-if="banniere?.image" :affiche="banniere" class="fond" />
      <ImageScene v-else scene="ensemble" class="fond" />
      <div class="conteneur dedans">
        <h1>{{ banniere?.titre || 'Agissez pour la santé, près de chez vous' }}</h1>
        <p>{{ banniere ? banniere.texte : 'Choisissez une campagne, prenez une mission.' }}</p>
        <div class="boutons">
          <LienAffiche v-if="banniere?.lien" :affiche="banniere" class="bouton" />
          <NuxtLink v-else to="/missions" class="bouton">Voir les missions</NuxtLink>
          <NuxtLink to="/inscription" class="bouton clair">Créer un compte</NuxtLink>
        </div>
      </div>
    </section>

    <div class="conteneur">
      <section v-if="publications.length" aria-labelledby="t-une">
        <h2 id="t-une">À la une</h2>
        <div class="cartes-images rangee" tabindex="0" role="group" aria-label="Publications">
          <CarteAffiche v-for="a in publications" :key="a.id" :affiche="a" />
        </div>
      </section>

      <section v-if="campagnes.length" aria-labelledby="t-campagnes">
        <header><h2 id="t-campagnes">Les campagnes</h2><NuxtLink to="/decouvrir" aria-label="Tout voir : les campagnes">Tout voir</NuxtLink></header>
        <div class="cartes-images rangee">
          <CarteCampagneOuverte v-for="c in campagnes" :key="c.reference" :campagne="c" niveau="h3" />
        </div>
      </section>

      <section v-if="missions.length" aria-labelledby="t-missions">
        <header><h2 id="t-missions">Les prochaines missions</h2><NuxtLink to="/missions" aria-label="Tout voir : les missions">Tout voir</NuxtLink></header>
        <div class="cartes-images rangee">
          <CarteMission v-for="m in missions" :key="m.id" :mission="m" niveau="h3" />
        </div>
      </section>

      <section v-if="evenements.length" aria-labelledby="t-evenements">
        <header><h2 id="t-evenements">Webinaires, exposés, lives</h2><NuxtLink to="/evenements" aria-label="Tout voir : les événements">Tout voir</NuxtLink></header>
        <div class="cartes-images rangee">
          <CarteEvenement v-for="e in evenements" :key="e.id" :evenement="e" niveau="h3" />
        </div>
      </section>

      <section aria-labelledby="t-aider">
        <h2 id="t-aider">Comment voulez-vous aider&nbsp;?</h2>
        <ul class="types">
          <li v-for="t in types" :key="t.cle">
            <NuxtLink :to="{ path: '/missions', query: { type: t.cle } }" class="carte" :style="{ '--type': t.couleur }">
              <span class="rond"><svg viewBox="0 0 24 24" aria-hidden="true"><path :d="t.trace" /></svg></span>
              <strong>{{ NOMS[t.cle] }}</strong>
              <span class="aide">{{ t.aide }}</span>
            </NuxtLink>
          </li>
        </ul>
      </section>

      <section v-if="rapports.length" aria-labelledby="t-rapports">
        <header><h2 id="t-rapports">Ce que les campagnes ont donné</h2><NuxtLink to="/rapports" aria-label="Tout voir : les rapports">Tout voir</NuxtLink></header>
        <div class="cartes-images rangee">
          <CarteRapport v-for="r in rapports" :key="r.campagne" :rapport="r" niveau="h3" />
        </div>
      </section>

      <section class="carte partenaires">
        <ImageScene scene="partenaire" />
        <div>
          <h2>Votre structure veut agir&nbsp;?</h2>
          <p>Prenez part à une mission, ou proposez votre campagne de sensibilisation.</p>
          <NuxtLink :to="vers('partenaire')" class="bouton">Devenir partenaire</NuxtLink>
        </div>
      </section>

      <p class="discret">
        <NuxtLink to="/confidentialite">Ce que l'outil ne recueille jamais</NuxtLink>
        <NuxtLink :to="vers('equipe')">Rejoindre l'équipe</NuxtLink>
      </p>
    </div>
  </div>
</template>

<style scoped>
.hero { position: relative; display: grid; align-items: end; min-height: min(62vh, 440px); margin-top: -16px; overflow: hidden; background: var(--banco); }
.fond { position: absolute; inset: 0; width: 100%; height: 100%; aspect-ratio: auto; object-fit: cover; }
/* Un voile sombre sous le texte : il se lit sur n'importe quelle photo. */
.hero::after { content: ''; position: absolute; inset: 0; background: linear-gradient(180deg, rgba(29, 26, 23, 0) 22%, rgba(29, 26, 23, 0.8) 62%, rgba(29, 26, 23, 0.9)); }
.dedans { position: relative; z-index: 1; padding-block: 90px 28px; color: #fff; }
.dedans h1 { max-width: 17ch; margin-bottom: 8px; font-size: clamp(1.7rem, 5vw, 2.9rem); }
.dedans p { max-width: 46ch; margin: 0 0 16px; font-size: 1.05rem; white-space: pre-line; }
.clair { background: #fff; color: var(--primaire-fonce); }
.clair:hover { background: var(--coton); }
section { margin-top: 30px; }
.hero { margin-top: -16px; }
h2 { margin: 0 0 12px; font-size: 1.35rem; }
header { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; }
header a { display: inline-flex; align-items: center; min-height: 40px; font-weight: 650; font-size: 0.92rem; }
.types { display: grid; gap: 10px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 148px), 1fr)); margin: 0; padding: 0; list-style: none; }
.types a { display: grid; justify-items: start; align-content: start; gap: 3px; height: 100%; padding: 14px; color: inherit; text-decoration: none; }
.types a:hover { border-color: var(--type); }
.rond { display: grid; place-items: center; width: 40px; height: 40px; margin-bottom: 4px; border-radius: 50%; background: var(--type); color: #fff; }
.rond svg { width: 21px; height: 21px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.partenaires { display: grid; padding: 0; overflow: hidden; }
.partenaires > div { padding: 18px; }
.partenaires h2 { margin-bottom: 6px; }
.partenaires .image-scene { height: 100%; min-height: 150px; }
.discret { display: flex; flex-wrap: wrap; justify-content: center; gap: 0 22px; margin: 18px 0 0; font-size: 0.84rem; }
.discret a { display: inline-flex; align-items: center; min-height: 44px; color: var(--texte-doux); }
/* Sur un téléphone, les cartes se font glisser du doigt : la page reste courte. */
@media (max-width: 640px) {
  .rangee.cartes-images { display: grid; grid-auto-flow: column; grid-template-columns: none; grid-auto-columns: min(78%, 280px); margin-inline: -16px; padding: 4px 16px 12px; overflow-x: auto; scroll-snap-type: x proximity; scroll-padding-inline: 16px; }
  .rangee > * { scroll-snap-align: start; }
  .rangee > :only-child { grid-column: 1 / -1; width: calc(100vw - 32px); }
  .types { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .hero .bouton { min-height: 44px; padding-inline: 1em; }
}
@media (min-width: 720px) {
  .hero { margin-top: -24px; }
  .partenaires { grid-template-columns: 1fr 1.2fr; }
  .partenaires > div { align-self: center; padding: 28px; }
}
</style>
