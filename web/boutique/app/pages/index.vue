<script setup lang="ts">
import type { ConseilResume } from '~/types/conseils'
import type { Metier, PageProduits, ProduitResume } from '~/types/catalogue'
import type { Exploration } from '~/types/explorer'

useSeoMeta({ title: 'Tenues médicales brodées à votre nom', description: 'Blouses, tuniques, pantalons et accessoires pour tous les métiers de la santé, fabriqués et brodés à Bamako. Espèces, Orange Money ou Moov Money.' })
const { data: metiers } = await useBoutiqueFetch<Metier[]>('/api/v1/metiers')
// Quatre tenues qui ne se ressemblent pas : une par rayon, dans l'ordre des rayons.
const RAYONS_VEDETTES = ['blouses-medicales', 'tuniques', 'pantalons', 'tenues-de-bloc']
const { data: tenues } = await useBoutiqueFetch<PageProduits>('/api/v1/produits', { query: { univers: 'tenues', par_page: 60 } })
const vedettes = computed(() => {
  const toutes = (tenues.value?.elements ?? []).filter(p => p.vendable_en_ligne)
  const choisies = RAYONS_VEDETTES.map(r => toutes.find(p => p.rayon_slug === r && p.est_nouveau) ?? toutes.find(p => p.rayon_slug === r))
    .filter((p): p is ProduitResume => !!p)
  return [...choisies, ...toutes.filter(p => !choisies.includes(p))].slice(0, 4)
})
const { data: conseils } = await useBoutiqueFetch<ConseilResume[]>('/api/v1/conseils')
const derniersConseils = computed(() => (conseils.value ?? []).slice(0, 3))
const { data: nuancier } = await useBoutiqueFetch<Exploration>('/api/v1/explorer', { query: { familles_seulement: true } })
const familles = computed(() => (nuancier.value?.familles ?? []).filter(f => f.nombre)
  // Noir ou blanc, selon la teinte : l'un des deux dépasse toujours 4,5:1.
  .map(f => ({ ...f, encre: luminance(f.hex) > 0.18 ? '#000000' : '#ffffff' })))
const compteSupprime = useRoute().query.compte === 'supprime'
const config = useRuntimeConfig()
const { numero: numeroWhatsapp } = await useWhatsapp()
const { paiement, suivi } = await useRegles()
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
  { titre: 'Cousu et brodé à Bamako', texte: 'Dans notre atelier, à votre nom et à votre fonction.' },
  { titre: 'Espèces ou mobile money', texte: `${paiement.value} Orange Money, Moov Money ou espèces.` },
  { titre: 'Suivi étape par étape', texte: suivi.value },
])
const CADEAUX = [
  { forme: 'montre', hex: '#e58fa5' }, { forme: 'calot', hex: '#1f4fa8', couleur: 'Wax bleu' }, { forme: 'badge', hex: '#2e8b6e' },
]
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

    <AtelierNom />
    <MessageVocal place="accueil" class="conteneur ecouter" />

    <section id="metiers" class="conteneur section">
      <div class="titre-section">
        <h2>Choisissez votre métier</h2>
        <NuxtLink to="/tenues-medicales">Toutes les tenues</NuxtLink>
      </div>
      <ul class="metiers">
        <li v-for="m in metiersActifs" :key="m.slug">
          <NuxtLink :to="`/metiers/${m.slug}`" class="metier">
            <span class="tuile"><VisuelArticle :forme="m.dessin.forme" :hex="m.dessin.hex" fond /></span>
            <strong>{{ m.nom }}</strong>
          </NuxtLink>
        </li>
      </ul>
    </section>

    <section class="bande-sable">
      <div class="conteneur">
        <div class="titre-section">
          <h2>Les tenues de l'atelier</h2>
          <NuxtLink to="/nouveautes">Les nouveautés</NuxtLink>
        </div>
        <GrilleProduits :produits="vedettes" />
      </div>
    </section>

    <section class="conteneur section" aria-labelledby="titre-offrir-accueil">
      <div class="offrir-accueil">
        <BoiteCadeau :objets="CADEAUX" />
        <div>
          <h2 id="titre-offrir-accueil">Offrez à une infirmière, à un infirmier</h2>
          <p>Des coffrets à son nom, sans taille à deviner, avec votre carte imprimée dans le colis.</p>
          <div class="appels"><NuxtLink to="/offrir" class="bouton">Trouver un cadeau</NuxtLink></div>
        </div>
      </div>
    </section>

    <ClientOnly><VusRecemment class="conteneur" /></ClientOnly>

    <section v-if="familles.length" class="section" aria-labelledby="titre-couleurs">
      <div class="conteneur titre-section">
        <h2 id="titre-couleurs">Une couleur par service</h2>
        <NuxtLink to="/explorer">Toutes les couleurs</NuxtLink>
      </div>
      <ul class="teintes">
        <li v-for="f in familles" :key="f.code">
          <NuxtLink :to="{ path: '/explorer', query: { famille: f.code } }" :style="{ background: f.hex, color: f.encre }">{{ f.nom }}</NuxtLink>
        </li>
      </ul>
    </section>

    <section class="structures">
      <div class="conteneur structures-contenu">
        <div class="equipe-structure" aria-hidden="true">
          <span v-for="(nom, i) in ['Awa Sidibé, infirmière', 'Moussa Koné, médecin', 'Mariam Diallo, sage-femme']" :key="nom">
            <Mannequin :haut="{ forme: 'tunique', hex: '#2e8b6e' }" :genre="i === 1 ? 'homme' : 'femme'" :nom="nom" cadrage="buste" />
          </span>
        </div>
        <div>
          <h2>Toute l'équipe dans la même tenue, chacun à son nom</h2>
          <p>
            Cliniques, CSCom, pharmacies : envoyez votre logo et la liste des noms. Vous recevez un devis
            en PDF, au prix professionnel.
          </p>
          <div class="appels">
            <NuxtLink to="/commande-equipe" class="bouton">Commander pour l'équipe</NuxtLink>
            <NuxtLink to="/services#structures" class="bouton bouton-secondaire">Demander un devis</NuxtLink>
          </div>
        </div>
      </div>
    </section>

    <StructuresClientes class="conteneur section" />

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

    <section class="conteneur section promesses" aria-label="Nos promesses">
      <p v-for="p in PROMESSES" :key="p.titre"><strong>{{ p.titre }}</strong>{{ p.texte }}</p>
    </section>
  </div>
</template>

<style scoped>
.ecouter { padding-top: 18px; }
.au-revoir { margin-top: 16px; }
.section { margin-top: clamp(48px, 6vw, 84px); }
.appels { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 20px; }
@media (max-width: 520px) { .appels .bouton { flex: 1 0 100%; min-height: 50px; } }

.titre-section { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 24px; }
.titre-section h2 { margin: 0; font-size: clamp(1.7rem, 3.2vw, 2.5rem); line-height: 1.1; }
.titre-section a { font-weight: 650; white-space: nowrap; }

.metiers { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(76px, 1fr)); gap: 18px 14px; }
.metier { display: grid; gap: 10px; text-align: center; color: var(--texte); text-decoration: none; }
.tuile { display: block; aspect-ratio: 4 / 5; border-radius: 18px; overflow: hidden; }
.metier:hover .tuile, .metier:focus-visible .tuile { box-shadow: 0 0 0 3px var(--primaire); }
.metier strong { font-size: clamp(0.82rem, 2.4vw, 1rem); line-height: 1.25; }

.bande-sable { margin-top: clamp(48px, 6vw, 84px); padding: clamp(40px, 5.5vw, 76px) 0; background: var(--sable); }

/* Espace « Offrir » : la boîte ouverte sur le rose de ses pages. */
.offrir-accueil { display: grid; gap: 8px; align-items: center; border-radius: 28px; background: var(--rose-pastel); overflow: hidden; }
.offrir-accueil .boite { max-width: 380px; margin: 0 auto; padding: 24px 24px 0; }
.offrir-accueil > div { padding: 18px 22px 28px; }
.offrir-accueil h2 { margin: 0 0 10px; font-size: clamp(1.7rem, 3.2vw, 2.5rem); line-height: 1.1; text-wrap: balance; }
.offrir-accueil p { margin: 0; }
@media (min-width: 820px) {
  .offrir-accueil { grid-template-columns: minmax(0, 0.8fr) minmax(0, 1.2fr); gap: 40px; }
  .offrir-accueil .boite { align-self: end; }
  .offrir-accueil > div { padding: 36px 40px 36px 0; }
}

/* Les couleurs en grandes bandes, d'un bord à l'autre de l'écran. */
.teintes { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(max(96px, 12.5%), 1fr)); }
.teintes a { display: flex; align-items: flex-end; min-height: clamp(120px, 16vw, 210px); padding: 12px 10px; font-weight: 700; line-height: 1.2; text-decoration: none; }
.teintes a:hover { text-decoration: underline; }
.teintes a:focus-visible { outline: 3px solid var(--accent); outline-offset: -5px; }

.structures { padding: clamp(40px, 6vw, 84px) 0; background: #cfe6dc; }
.structures-contenu { display: grid; gap: 28px; align-items: center; }
@media (min-width: 820px) { .structures-contenu { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 64px; } }
.structures h2 { margin: 0 0 14px; font-size: clamp(1.7rem, 3.2vw, 2.5rem); line-height: 1.1; text-wrap: balance; }
.equipe-structure { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.equipe-structure span { aspect-ratio: 3 / 5; border-radius: 12px; overflow: hidden; }

.promesses { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 250px), 1fr)); gap: 24px; }
.promesses p { margin: 0; padding-top: 14px; border-top: 2px dashed var(--accent); color: var(--texte-doux); }
.promesses strong { display: block; font-size: 1.1rem; color: var(--texte); }

.whatsapp { display: flex; gap: 14px; align-items: center; padding: 16px 18px; border-radius: var(--rayon); background: #e7f7ee; color: var(--texte); text-decoration: none; }
.whatsapp:hover { background: #d5f0e1; }
.whatsapp span:last-child { display: grid; gap: 2px; }
.whatsapp small { color: #3c3b57; font-size: 0.9rem; }
.pastille-whatsapp { width: 46px; height: 46px; border-radius: 50%; background: #177a4a; display: grid; place-items: center; flex-shrink: 0; }
.pastille-whatsapp svg { fill: none; stroke: #fff; stroke-width: 2; stroke-linejoin: round; }

.autres { display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(min(100%, 190px), 1fr)); }
.autre { display: grid; gap: 6px; padding: 18px; color: inherit; text-decoration: none; align-content: start; }
.autre:hover { border-color: var(--primaire); }
.autre span { color: var(--texte-doux); font-size: 0.92rem; }
</style>
