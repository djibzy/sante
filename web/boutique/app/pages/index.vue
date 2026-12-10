<script setup lang="ts">
import type { ConseilResume } from '~/types/conseils'
import type { Metier, PageProduits, Rayon } from '~/types/catalogue'
import type { Exploration } from '~/types/explorer'

useSeoMeta({ title: 'Tenues médicales brodées à votre nom', description: 'Blouses, tuniques, pantalons et accessoires pour tous les métiers de la santé, fabriqués et brodés à Bamako. Espèces, Orange Money ou Moov Money.' })
const { data: rayons } = await useBoutiqueFetch<Rayon[]>('/api/v1/rayons')
const { data: metiers } = await useBoutiqueFetch<Metier[]>('/api/v1/metiers')
const { data: nouveautes } = await useBoutiqueFetch<PageProduits>('/api/v1/produits', { query: { nouveau: true, tri: 'nouveautes', par_page: 4 } })
const { data: essentiels } = await useBoutiqueFetch<PageProduits>('/api/v1/produits', { query: { collection: 'Essentielle', par_page: 4 } })
const { data: conseils } = await useBoutiqueFetch<ConseilResume[]>('/api/v1/conseils')
const derniersConseils = computed(() => (conseils.value ?? []).slice(0, 3))
const { data: nuancier } = await useBoutiqueFetch<Exploration>('/api/v1/explorer', { query: { familles_seulement: true } })
const familles = computed(() => (nuancier.value?.familles ?? []).filter(f => f.nombre))
const tenues = computed(() => (rayons.value ?? []).filter(r => r.univers === 'tenues'))
const compteSupprime = useRoute().query.compte === 'supprime'
const config = useRuntimeConfig()
const { numero: numeroWhatsapp } = await useWhatsapp()
const { paiement, suivi } = await useRegles()
// Photo d'accueil (NUXT_PUBLIC_PHOTO_ACCUEIL) : des soignants en tenue Bibou. Sans elle, l'équipe
// est dessinée aux couleurs de la boutique.
const photo = computed(() => String(config.public.photoAccueil ?? ''))
const whatsapp = computed(() => numeroWhatsapp.value
  ? `https://wa.me/${numeroWhatsapp.value}?text=${encodeURIComponent('Bonjour Bibou, j\'ai une question sur une tenue.')}`
  : null)

// Chaque métier a sa tenue dessinée, dans la couleur que l'on voit le plus dans ce service.
const TEINTES: Record<string, { forme: string, hex: string }> = {
  'infirmier': { forme: 'tunique', hex: '#1f4fa8' },
  'sage-femme': { forme: 'tunique', hex: '#e58fa5' },
  'medecin': { forme: 'blouse', hex: '#ffffff' },
  'pharmacie': { forme: 'blouse', hex: '#9fd8c8' },
  'laboratoire': { forme: 'blouse', hex: '#9fc9ea' },
  'dentiste': { forme: 'tunique', hex: '#1aa6a6' },
  'aide-soignant': { forme: 'tunique', hex: '#2e8b6e' },
  'etudiant': { forme: 'blouse', hex: '#ffffff' },
}
const metiersActifs = computed(() => (metiers.value ?? []).filter(m => m.nombre_produits)
  .map(m => ({ ...m, dessin: TEINTES[m.slug] ?? { forme: 'tunique', hex: '#1000d0' } })))

const PROMESSES = computed(() => [
  { titre: 'Cousu et brodé à Bamako', texte: 'Dans notre atelier, à votre nom et à votre fonction.', trace: 'M4 20L16 8M14 4l6 6M6 14l4 4' },
  { titre: 'Espèces ou mobile money', texte: `${paiement.value} Orange Money, Moov Money ou espèces.`, trace: 'M8 2h8a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zM10 18h4' },
  { titre: 'Suivi étape par étape', texte: suivi.value, trace: 'M3 7h11v9H3zM14 10h4l3 3v3h-7M7 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM17 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4z' },
])
const AUTRES = [
  { titre: 'Kits de soins', texte: 'Hygiène, premiers secours, relais communautaires.', lien: '/rayons/kits', picto: 'kits' },
  { titre: 'Matériel médical', texte: 'Thermomètres, tensiomètres, et le pharmacien partenaire.', lien: '/rayons/materiel-medical', picto: 'materiel-medical' },
  { titre: 'Campagnes de sensibilisation', texte: 'T-shirts, affiches et boîtes à images avec notre studio.', lien: '/rayons/campagnes', picto: 'campagnes' },
  { titre: 'Votre structure à vos couleurs', texte: 'Votre logo : la peinture de vos murs et les tenues de votre équipe.', lien: '/a-vos-couleurs', picto: 'blouses-medicales' },
  { titre: 'Entretien du linge', texte: 'Tenues et draps collectés, lavés, rendus comptés pièce par pièce.', lien: `${config.public.sitePrestations}/entretien-du-linge`, picto: 'entretien' },
]
</script>

<template>
  <div>
    <p v-if="compteSupprime" class="conteneur alerte alerte-succes au-revoir" role="status">
      Votre compte est supprimé. Merci d'avoir fait confiance à Bibou.
    </p>

    <section class="bandeau">
      <div class="conteneur bandeau-contenu">
        <div class="visuel-accueil">
          <img v-if="photo" :src="photo" alt="Des soignants de Bamako en tenues Bibou" class="photo-accueil" width="640" height="560">
          <div v-else class="equipe" aria-hidden="true">
            <IllustrationArticle forme="tunique" hex="#1aa6a6" class="membre gauche" />
            <IllustrationArticle forme="tunique" hex="#e58fa5" class="membre droite" />
            <IllustrationArticle forme="blouse" hex="#ffffff" brode class="membre centre" />
          </div>
        </div>
        <div class="accroche">
          <p class="surtitre">Fabriqué et brodé à Bamako</p>
          <h1>Votre tenue médicale, brodée à votre nom</h1>
          <p class="sous-titre">
            Vous soignez toute la journée. Nous cousons pour vous des tenues confortables, à votre taille
            et à votre nom, livrées chez vous ou à votre service.
          </p>
          <div class="appels">
            <NuxtLink to="/tenues-medicales" class="bouton bouton-sourire">Trouver ma tenue</NuxtLink>
            <NuxtLink to="/commande-equipe" class="bouton bouton-clair">J'habille toute mon équipe</NuxtLink>
          </div>
        </div>
      </div>
    </section>

    <section class="promesses" aria-label="Nos promesses">
      <div class="conteneur promesses-contenu">
        <div v-for="p in PROMESSES" :key="p.titre" class="promesse">
          <svg width="28" height="28" viewBox="0 0 24 24" aria-hidden="true"><path :d="p.trace" /></svg>
          <span><strong>{{ p.titre }}</strong><small>{{ p.texte }}</small></span>
        </div>
      </div>
    </section>

    <section id="metiers" class="section">
      <div class="conteneur titre-section">
        <h2>Vous êtes…</h2>
        <NuxtLink to="/tenues-medicales">Toutes les tenues</NuxtLink>
      </div>
      <ul class="conteneur defile metiers">
        <li v-for="m in metiersActifs" :key="m.slug">
          <NuxtLink :to="`/metiers/${m.slug}`" class="metier">
            <span class="rond"><IllustrationArticle :forme="m.dessin.forme" :hex="m.dessin.hex" fond /></span>
            <strong>{{ m.nom }}</strong>
            <small>{{ m.nombre_produits }} articles</small>
          </NuxtLink>
        </li>
      </ul>
    </section>

    <section class="conteneur section">
      <div class="titre-section">
        <h2>Les essentiels</h2>
        <NuxtLink to="/collection/Essentielle">Toute la collection</NuxtLink>
      </div>
      <GrilleProduits :produits="essentiels?.elements ?? []" />
    </section>

    <ClientOnly><VusRecemment class="conteneur" /></ClientOnly>

    <section v-if="familles.length" class="conteneur section">
      <div class="nuancier">
        <div class="titre-section">
          <h2>Une couleur par service ?</h2>
          <NuxtLink to="/explorer">Toutes les couleurs</NuxtLink>
        </div>
        <p class="aide-section">Touchez une couleur : Bibou vous montre tout ce qui existe dans cette teinte.</p>
        <ul class="couleurs-accueil">
          <li v-for="f in familles" :key="f.code">
            <NuxtLink :to="{ path: '/explorer', query: { famille: f.code } }">
              <span class="disque" :style="{ background: f.hex }" aria-hidden="true" />
              <span>{{ f.nom }}</span>
            </NuxtLink>
          </li>
        </ul>
      </div>
    </section>

    <section class="broderie">
      <div class="conteneur broderie-contenu">
        <div class="poitrine" aria-hidden="true">
          <span class="fil-nom">Aminata Traoré</span>
          <span class="fil-fonction">Sage-femme</span>
        </div>
        <div>
          <p class="surtitre">Offert sur les tenues brodables</p>
          <h2>Votre nom sur votre poitrine</h2>
          <p>
            Écrivez votre nom et votre fonction sur la fiche du produit. Nous vérifions l'orthographe
            avec vous avant de broder : vos patients sauront tout de suite qui les soigne.
          </p>
          <NuxtLink to="/broderie" class="bouton bouton-blanc">Comment ça marche</NuxtLink>
        </div>
      </div>
    </section>

    <section class="conteneur section">
      <div class="titre-section">
        <h2>Nouveautés</h2>
        <NuxtLink to="/nouveautes">Toutes les nouveautés</NuxtLink>
      </div>
      <GrilleProduits :produits="nouveautes?.elements ?? []" />
    </section>

    <section class="conteneur section">
      <div class="structures">
        <div class="equipe-structure" aria-hidden="true">
          <IllustrationArticle forme="tunique" hex="#2e8b6e" brode class="membre" />
          <IllustrationArticle forme="tunique" hex="#2e8b6e" brode class="membre" />
          <IllustrationArticle forme="tunique" hex="#2e8b6e" brode class="membre" />
        </div>
        <div>
          <h2>Cliniques, CSCom, pharmacies</h2>
          <p>
            Toute votre équipe dans la même tenue, chacun à son nom, avec le logo de votre structure.
            Un devis en PDF et le prix professionnel.
          </p>
          <div class="appels">
            <NuxtLink to="/commande-equipe" class="bouton">Commander pour l'équipe</NuxtLink>
            <NuxtLink to="/services#structures" class="bouton bouton-secondaire">Demander un devis</NuxtLink>
          </div>
        </div>
      </div>
    </section>

    <StructuresClientes class="conteneur section" />

    <section class="conteneur section">
      <div class="titre-section"><h2>Par type de tenue</h2></div>
      <ul class="defile types">
        <li v-for="r in tenues" :key="r.slug">
          <NuxtLink :to="`/rayons/${r.slug}`" class="type">
            <ChartePictogramme :type="r.slug" :taille="56" />
            <strong>{{ r.nom }}</strong>
          </NuxtLink>
        </li>
      </ul>
    </section>

    <section v-if="derniersConseils.length" class="conteneur section">
      <div class="titre-section">
        <h2>Conseils</h2>
        <NuxtLink to="/conseils">Tous les conseils</NuxtLink>
      </div>
      <CartesConseils :conseils="derniersConseils" />
    </section>

    <section v-if="whatsapp" class="conteneur section">
      <a :href="whatsapp" target="_blank" rel="noopener" class="whatsapp">
        <span class="pastille-whatsapp"><svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20l1.3-4A8 8 0 1 1 8 18.7z" /></svg></span>
        <span><strong>Une question sur une taille, une couleur ?</strong><small>Écrivez-nous sur WhatsApp : une personne de l'atelier vous répond.</small></span>
      </a>
    </section>

    <section class="conteneur section">
      <div class="titre-section">
        <h2>Nos autres services</h2>
        <NuxtLink to="/services">Tout voir</NuxtLink>
      </div>
      <div class="autres">
        <NuxtLink v-for="a in AUTRES" :key="a.titre" :to="a.lien" class="carte autre">
          <ChartePictogramme :type="a.picto" :taille="48" />
          <strong>{{ a.titre }}</strong>
          <span>{{ a.texte }}</span>
        </NuxtLink>
      </div>
    </section>
  </div>
</template>

<style scoped>
.au-revoir { margin-top: 16px; }
.section { margin-top: 44px; }
.surtitre { margin: 0 0 8px; font-size: 0.8rem; font-weight: 800; letter-spacing: 0.08em; text-transform: uppercase; color: var(--accent); }

/* Bandeau d'accueil : l'équipe en tenue, puis la promesse. */
.bandeau { background: var(--primaire); color: #fff; overflow: hidden; }
.bandeau-contenu { display: grid; grid-template-columns: minmax(0, 1fr); align-items: center; gap: 0; padding: 0; }
@media (min-width: 820px) {
  .bandeau-contenu { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 40px; padding: 40px 16px; }
  .accroche { order: -1; }
}
.visuel-accueil { background: #d9d6fb; min-height: 260px; display: grid; place-items: center; }
@media (min-width: 820px) { .visuel-accueil { border-radius: 24px; min-height: 380px; } }
.photo-accueil { width: 100%; height: 100%; max-height: 420px; object-fit: cover; }
@media (min-width: 820px) { .photo-accueil { border-radius: 24px; } }
.equipe { position: relative; width: min(320px, 82vw); height: 260px; }
@media (min-width: 820px) { .equipe { width: 420px; height: 340px; } }
.membre { position: absolute; width: 46%; height: auto; }
.gauche { left: -6%; top: 48px; transform: rotate(-6deg); }
.droite { right: -6%; top: 48px; transform: rotate(6deg); }
.centre { left: 24%; top: 10px; width: 52%; filter: drop-shadow(0 8px 16px rgba(23, 21, 58, 0.18)); }
.accroche { padding: 26px 16px 30px; }
@media (min-width: 820px) { .accroche { padding: 0; } }
.bandeau h1 { max-width: 16ch; margin-bottom: 14px; }
.sous-titre { max-width: 520px; color: #dcdafb; font-size: 1.05rem; }
.appels { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 6px; }
@media (max-width: 520px) { .bandeau .appels .bouton { flex: 1 0 100%; min-height: 50px; } }
.bouton-clair { background: transparent; color: #fff; border: 1.5px solid rgba(255, 255, 255, 0.7); }
.bouton-clair:hover { background: rgba(255, 255, 255, 0.12); }

.promesses { border-bottom: 1px solid var(--bordure); }
.promesses-contenu { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr)); gap: 14px 24px; padding-top: 20px; padding-bottom: 20px; }
.promesse { display: flex; gap: 12px; align-items: flex-start; }
.promesse svg { flex-shrink: 0; fill: none; stroke: var(--primaire); stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
.promesse span { display: grid; gap: 1px; }
.promesse small { color: var(--texte-doux); font-size: 0.88rem; }

.titre-section { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin-bottom: 14px; }
.titre-section h2 { margin: 0; font-size: 1.45rem; }
.titre-section a { font-weight: 650; white-space: nowrap; }
.aide-section { color: var(--texte-doux); margin-top: -6px; }

/* Rangées qui défilent du doigt sur le téléphone, en grille sur un grand écran. */
.defile { list-style: none; margin-top: 0; margin-bottom: 0; display: flex; gap: 14px; overflow-x: auto; scroll-snap-type: x proximity; padding-bottom: 6px; }
.defile li { scroll-snap-align: start; flex-shrink: 0; }
.metiers { padding-left: 16px; padding-right: 16px; }
.metier { display: grid; justify-items: center; gap: 4px; width: 96px; text-align: center; color: var(--texte); text-decoration: none; }
.rond { width: 84px; height: 84px; border-radius: 50%; overflow: hidden; box-shadow: 0 0 0 2px var(--surface), 0 0 0 4px var(--primaire-clair); transition: box-shadow 0.15s; }
.metier:hover .rond, .metier:focus-visible .rond { box-shadow: 0 0 0 2px var(--surface), 0 0 0 4px var(--primaire); }
.metier strong { font-size: 0.88rem; line-height: 1.25; }
.metier small { color: var(--texte-doux); font-size: 0.78rem; }

.nuancier { padding: 22px 20px; border-radius: var(--rayon); background: var(--fond-doux); }
.couleurs-accueil { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; grid-template-columns: repeat(auto-fill, minmax(84px, 1fr)); }
.couleurs-accueil a { display: grid; justify-items: center; gap: 6px; padding: 10px 4px; border-radius: 14px; color: var(--texte); text-decoration: none; font-size: 0.85rem; font-weight: 650; text-align: center; line-height: 1.25; }
.couleurs-accueil a:hover, .couleurs-accueil a:focus-visible { background: var(--surface); }
.disque { width: 52px; height: 52px; border-radius: 50%; box-shadow: inset 0 0 0 1px rgba(23, 21, 58, 0.2), 0 2px 6px rgba(23, 21, 58, 0.12); }

.broderie { margin-top: 48px; background: var(--texte); color: #fff; }
.broderie-contenu { display: grid; gap: 26px; padding-top: 32px; padding-bottom: 34px; align-items: center; }
@media (min-width: 820px) { .broderie-contenu { grid-template-columns: 340px minmax(0, 1fr); gap: 48px; } }
.broderie h2 { margin-top: 0; font-size: 1.6rem; }
.broderie p { color: #d6d4ec; max-width: 560px; }
.poitrine { aspect-ratio: 4 / 3; border-radius: var(--rayon); background: #fff; display: grid; place-content: center; gap: 2px; text-align: center; }
.fil-nom { font-family: Georgia, 'Times New Roman', serif; font-style: italic; font-size: 1.7rem; color: var(--primaire); }
.fil-fonction { font-weight: 650; color: var(--primaire); }
.bouton-blanc { background: #fff; color: var(--primaire); }
.bouton-blanc:hover { background: var(--primaire-clair); }

.structures { display: grid; gap: 22px; padding: 24px; border-radius: var(--rayon); background: #e2f3ee; align-items: center; }
@media (min-width: 820px) { .structures { grid-template-columns: 300px minmax(0, 1fr); gap: 40px; } }
.structures h2 { margin-top: 0; }
.equipe-structure { display: flex; justify-content: center; }
.equipe-structure .membre { position: static; width: 33%; max-width: 110px; margin: 0 -8px; }

.types { padding-left: 0; padding-right: 0; }
.type { display: grid; justify-items: center; gap: 8px; width: 120px; padding: 14px 8px; text-align: center; color: inherit; text-decoration: none; border-radius: var(--rayon); background: var(--fond-doux); font-size: 0.9rem; }
.type:hover { background: var(--primaire-clair); }

.whatsapp { display: flex; gap: 14px; align-items: center; padding: 16px 18px; border-radius: var(--rayon); background: #e7f7ee; color: var(--texte); text-decoration: none; }
.whatsapp:hover { background: #d5f0e1; }
.whatsapp span:last-child { display: grid; gap: 2px; }
.whatsapp small { color: #3c3b57; font-size: 0.9rem; }
.pastille-whatsapp { width: 46px; height: 46px; border-radius: 50%; background: #177a4a; display: grid; place-items: center; flex-shrink: 0; }
.pastille-whatsapp svg { fill: none; stroke: #fff; stroke-width: 2; stroke-linejoin: round; }

.autres { display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 230px), 1fr)); }
.autre { display: grid; gap: 6px; padding: 18px; color: inherit; text-decoration: none; align-content: start; }
.autre:hover { border-color: var(--primaire); }
.autre span { color: var(--texte-doux); font-size: 0.92rem; }
</style>
