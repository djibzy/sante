<script setup lang="ts">
import type { PageProduits, ProduitResume } from '~/types/catalogue'
import type { CoffretsEcrits } from '~/utils/cadeaux'

// Offrir à une infirmière, un infirmier : coffrets, idées sans taille à deviner, carte à écrire.
// Les articles sont ceux de la boutique ; panier, atelier, paiement et livraison sont les mêmes.
useSeoMeta({
  title: 'Offrir à une infirmière, un infirmier',
  description: 'Coffrets et petits cadeaux pour les soignants, brodés ou gravés à leur nom à Bamako, avec votre carte.',
})
const lire = (rayon: string) => useBoutiqueFetch<PageProduits>('/api/v1/produits', { key: `offrir-${rayon}`, query: { rayon, par_page: 60 } })
const [accessoires, bloc, materiel, objets] = await Promise.all([
  lire('accessoires'), lire('tenues-de-bloc'), lire('materiel-medical'), lire('objets-a-offrir'),
])
const aPersonnaliser = computed(() => (objets.data.value?.elements ?? []).filter(p => outilDuProduit(p.modeles_outil)))

const idees = computed(() => [accessoires, bloc, materiel].flatMap(d => d.data.value?.elements ?? []).filter(estOffrable))
const { data: ecrits } = await useBoutiqueFetch<CoffretsEcrits>('/api/v1/coffrets', { key: 'coffrets-boutique' })
const coffrets = computed(() => coffretsAOffrir(ecrits.value).flatMap((coffret) => {
  const produits = coffret.articles.map(slug => idees.value.find(p => p.slug === slug))
  return produits.every((p): p is ProduitResume => !!p) ? [{ coffret, produits }] : []
}))
const familles = computed(() => FAMILLES_CADEAUX.flatMap((f) => {
  const produits = idees.value.filter(p => f.formes.includes(formeDe(p) ?? ''))
  // Un tissu wax d'abord, sinon l'article le plus coloré : la tuile donne envie.
  const vitrine = produits.find(p => p.collection === 'Wax') ?? produits[0]
  return vitrine ? [{ ...f, forme: formeDe(vitrine)!, hex: teinteDe(vitrine), couleur: vitrine.couleurs[0]?.nom ?? null }] : []
}))

const BUDGETS = [
  { cle: 'petit', nom: 'Jusqu\'à 3 000 FCFA', min: 0, max: 3000 },
  { cle: 'moyen', nom: '3 000 à 6 000 FCFA', min: 3001, max: 6000 },
  { cle: 'grand', nom: 'Plus de 6 000 FCFA', min: 6001, max: Infinity },
]
const famille = ref<string | null>(null)
const budget = ref<string | null>(null)
const budgets = computed(() => BUDGETS.filter(b => idees.value.some(p => p.prix_public! >= b.min && p.prix_public! <= b.max)))
const choisies = computed(() => {
  const f = FAMILLES_CADEAUX.find(x => x.cle === famille.value)
  const b = BUDGETS.find(x => x.cle === budget.value)
  return idees.value
    .filter(p => (!f || f.formes.includes(formeDe(p) ?? '')) && (!b || (p.prix_public! >= b.min && p.prix_public! <= b.max)))
    .sort((x, y) => x.prix_public! - y.prix_public!)
})
function choisirFamille(cle: string) {
  famille.value = famille.value === cle ? null : cle
  budget.value = null
  document.getElementById('idees')?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
}

const { cadeau } = useCadeau()
const { nombre } = usePanier()
const carteGardee = ref(false)
function garderLaCarte() {
  cadeau.value.actif = true
  if (nombre.value) return navigateTo('/panier')
  carteGardee.value = true
}

const VITRINE = [
  { forme: 'calot', hex: '#1f4fa8', couleur: 'Wax bleu' },
  { forme: 'montre', hex: '#e58fa5' },
  { forme: 'trousse', hex: '#f4a07a' },
  { forme: 'badge', hex: '#2e8b6e' },
]
const ETAPES = [
  { titre: 'Vous choisissez', texte: 'Un coffret, ou les cadeaux de votre choix. Aucune taille à deviner.' },
  { titre: 'Nous préparons', texte: 'Le nom est brodé ou gravé à Bamako, votre carte est imprimée. Aucun prix dans le colis.' },
  { titre: 'Vous offrez', texte: 'Nous livrons à la maison ou au service, ou vous passez le prendre. La personne n\'a rien à payer.' },
]
</script>

<template>
  <div class="offrir">
    <section class="ouverture" aria-labelledby="titre-offrir">
      <div class="conteneur ouverture-contenu">
        <div>
          <h1 id="titre-offrir">Un cadeau pour l'infirmière, l'infirmier qui compte pour vous</h1>
          <p>Un diplôme, un anniversaire, un merci après une hospitalisation : offrez-lui ce qui l'accompagne à chaque garde, à son nom.</p>
          <div class="appels">
            <a href="#coffrets" class="bouton">Voir les coffrets</a>
            <a href="#carte" class="bouton bouton-secondaire">Écrire ma carte</a>
            <ChartePartager titre="Offrir à une infirmière, un infirmier" detail="Coffrets et petits cadeaux à leur nom, par Bibou." class="bouton-discret" />
          </div>
        </div>
        <BoiteCadeau :objets="VITRINE" class="boite-ouverture" />
      </div>
    </section>

    <section v-if="familles.length" class="conteneur bloc-offrir" aria-labelledby="titre-familles">
      <h2 id="titre-familles">Que voulez-vous offrir ?</h2>
      <ul class="ronds">
        <li v-for="f in familles" :key="f.cle">
          <button type="button" :aria-pressed="famille === f.cle" @click="choisirFamille(f.cle)">
            <span class="rond" :class="`teinte-${f.teinte}`"><IllustrationArticle :forme="f.forme" :hex="f.hex" :couleur="f.couleur" /></span>
            {{ f.nom }}
          </button>
        </li>
        <li>
          <NuxtLink to="/tenues-medicales">
            <span class="rond teinte-peche"><IllustrationArticle forme="tunique" hex="#e2597f" brode /></span>
            Une tenue, si vous savez sa taille
          </NuxtLink>
        </li>
      </ul>
    </section>

    <section v-if="coffrets.length" id="coffrets" class="conteneur bloc-offrir" aria-labelledby="titre-coffrets">
      <h2 id="titre-coffrets">Les coffrets prêts à offrir</h2>
      <div class="coffrets">
        <CarteCoffret v-for="c in coffrets" :key="c.coffret.cle" :coffret="c.coffret" :produits="c.produits" />
      </div>
    </section>

    <section v-if="aPersonnaliser.length" id="objets" class="conteneur bloc-offrir" aria-labelledby="titre-objets">
      <h2 id="titre-objets">Un objet à son nom</h2>
      <p class="sous-titre">Dessinez-le en 3D avec son nom ou votre logo. Nous vous donnons le prix avant de commencer.</p>
      <GrilleProduits :produits="aPersonnaliser" />
    </section>

    <section id="idees" class="conteneur bloc-offrir" aria-labelledby="titre-idees">
      <h2 id="titre-idees">Composez votre cadeau</h2>
      <div class="filtres" role="group" aria-label="Budget">
        <button type="button" :aria-pressed="!famille && !budget" @click="famille = null; budget = null">Tout</button>
        <button v-for="b in budgets" :key="b.cle" type="button" :aria-pressed="budget === b.cle" @click="budget = budget === b.cle ? null : b.cle">{{ b.nom }}</button>
        <button v-if="famille" type="button" aria-pressed="true" @click="famille = null">
          {{ FAMILLES_CADEAUX.find(f => f.cle === famille)?.nom }} ✕<span class="visuellement-cache"> (retirer ce filtre)</span>
        </button>
      </div>
      <GrilleProduits :produits="choisies" />
    </section>

    <OffrirUneCarte />

    <section id="carte" class="bande-carte" aria-labelledby="titre-carte">
      <div class="conteneur">
        <h2 id="titre-carte">Votre carte, avec vos mots</h2>
        <p class="sous-titre">Imprimée et glissée dans le colis, sans supplément.</p>
        <ComposerCarte />
        <div class="suite-carte">
          <button type="button" class="bouton" @click="garderLaCarte">{{ nombre ? 'Joindre la carte à mon panier' : 'Garder ma carte' }}</button>
          <p v-if="carteGardee && !nombre" role="status">Votre carte est gardée sur cet appareil. <a href="#coffrets">Choisissez maintenant le cadeau</a>.</p>
        </div>
      </div>
    </section>

    <section class="conteneur bloc-offrir" aria-labelledby="titre-etapes">
      <h2 id="titre-etapes">Comment ça se passe</h2>
      <ol class="etapes">
        <li v-for="e in ETAPES" :key="e.titre"><h3>{{ e.titre }}</h3><p>{{ e.texte }}</p></li>
      </ol>
    </section>

    <section class="conteneur bloc-offrir">
      <div class="service">
        <div class="trio" aria-hidden="true">
          <Mannequin :haut="{ forme: 'tunique', hex: '#e58fa5' }" genre="femme" nom="Awa" cadrage="buste" />
          <Mannequin :haut="{ forme: 'tunique', hex: '#1f4fa8' }" genre="homme" nom="Moussa" cadrage="buste" />
        </div>
        <div>
          <h2>Offrir à tout un service</h2>
          <p>Familles, associations, directions : une tenue ou un cadeau pour chacun, à son nom. Pensez au 12 mai, journée internationale des infirmières et infirmiers, et au 5 mai pour les sages-femmes.</p>
          <div class="appels">
            <NuxtLink to="/commande-equipe" class="bouton">Habiller toute l'équipe</NuxtLink>
            <NuxtLink to="/contact" class="bouton bouton-secondaire">Nous en parler</NuxtLink>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.ouverture { background: var(--rose-pastel); }
.ouverture-contenu { display: grid; gap: 20px; align-items: center; padding-top: 34px; padding-bottom: 0; }
.ouverture h1 { margin: 0; font-size: clamp(2.1rem, 4.6vw, 3.5rem); line-height: 1.06; text-wrap: balance; }
.ouverture p { margin: 16px 0 0; font-size: 1.1rem; max-width: 34em; }
.boite-ouverture { max-width: 460px; justify-self: center; }
.appels { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 22px; }
.appels .bouton { min-height: 50px; }
@media (max-width: 520px) { .appels .bouton { flex: 1 0 100%; } }
@media (min-width: 820px) {
  .ouverture-contenu { grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr); gap: 48px; padding-top: 40px; }
  .boite-ouverture { max-width: 540px; }
  .ouverture-contenu > div { padding-bottom: 40px; }
}

.bloc-offrir { margin-top: clamp(44px, 5.5vw, 76px); scroll-margin-top: 130px; }
.bloc-offrir h2, .bande-carte h2 { margin: 0 0 22px; font-size: clamp(1.7rem, 3.2vw, 2.4rem); line-height: 1.12; text-wrap: balance; }

.ronds { list-style: none; margin: 0; padding: 0; display: grid; gap: 22px 16px; grid-template-columns: repeat(auto-fit, minmax(128px, 1fr)); }
.ronds button, .ronds a {
  width: 100%; display: grid; justify-items: center; align-content: start; gap: 10px; padding: 0; border: 0; background: none;
  color: var(--texte); font: inherit; font-weight: 700; line-height: 1.25; text-align: center; text-decoration: none; cursor: pointer;
}
.rond { width: min(100%, 158px); aspect-ratio: 1; border-radius: 50%; display: grid; place-items: center; background: var(--fond-teinte); transition: transform var(--duree); }
.rond .illustration { width: 62%; height: auto; }
.ronds button:hover .rond, .ronds a:hover .rond { transform: scale(1.04); }
.ronds button[aria-pressed='true'] .rond { box-shadow: 0 0 0 3px var(--primaire); }
@media (max-width: 560px) { .ronds { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px 10px; font-size: 0.92rem; } }

.coffrets { display: grid; gap: 18px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 250px), 1fr)); }

.filtres { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 22px; }
.filtres button {
  min-height: 44px; padding: 0 16px; border: 1.5px solid var(--bordure); border-radius: 999px; background: var(--surface);
  color: var(--texte); font: inherit; font-weight: 650; cursor: pointer;
}
.filtres button[aria-pressed='true'] { background: var(--primaire); border-color: var(--primaire); color: #fff; }

.bande-carte { margin-top: clamp(44px, 5.5vw, 76px); padding: clamp(36px, 5vw, 64px) 0; background: var(--lilas-pastel); scroll-margin-top: 110px; }
.bande-carte h2 { margin-bottom: 6px; }
.sous-titre { margin: 0 0 22px; }
@media (min-width: 900px) { .bande-carte .composer-carte { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 56px; } }
.suite-carte { margin-top: 20px; display: flex; flex-wrap: wrap; gap: 14px; align-items: center; }
.suite-carte p { margin: 0; }

.etapes { counter-reset: etape; list-style: none; margin: 0; padding: 0; display: grid; gap: 22px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 250px), 1fr)); }
.etapes li { counter-increment: etape; }
.etapes li::before {
  content: counter(etape); display: grid; place-items: center; width: 46px; height: 46px; border-radius: 50%;
  background: var(--menthe-pastel); font-family: var(--police-titres); font-size: 1.3rem;
}
.etapes h3 { margin: 12px 0 4px; font-size: 1.2rem; }
.etapes p { margin: 0; color: var(--texte-doux); }

.service { display: grid; gap: 24px; align-items: center; border-radius: 28px; overflow: hidden; background: var(--menthe-pastel); }
.service > div:last-child { padding: 0 22px 28px; }
.service h2 { margin-bottom: 12px; }
.service p { margin: 0; }
.trio { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
.trio > * { aspect-ratio: 4 / 5; }
@media (min-width: 820px) {
  .service { grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.1fr); gap: 44px; }
  .service > div:last-child { padding: 32px 40px 32px 0; }
}
</style>
