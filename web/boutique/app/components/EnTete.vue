<script setup lang="ts">
import type { Metier, Rayon } from '~/types/catalogue'

// En-tête de la boutique : bandeau d'annonce, recherche, « Mon espace », WhatsApp, panier, puis
// sept entrées de menu dont trois s'ouvrent en sous-menu (tenues, kits et matériel, structures).
// Le tiroir du téléphone reprend le même rangement.
const route = useRoute()
const config = useRuntimeConfig()
const { nombre } = usePanier()
const { nombre: favoris } = useFavoris()
// Un compte de l'équipe retrouve son espace depuis la boutique ; un client ne le voit pas.
const { aLeRole } = useSession()
const espaceEquipe = computed(() => aLeRole('boutique:admin')
  ? { nom: 'Gestion', lien: '/gestion/tableau-de-bord' }
  : aLeRole('boutique:atelier') ? { nom: 'Atelier', lien: '/atelier' }
    : aLeRole('boutique:partenaire') ? { nom: 'Mes travaux', lien: '/partenaire' } : null)
const { data: rayons } = await useBoutiqueFetch<Rayon[]>('/api/v1/rayons')
const { data: metiers } = await useBoutiqueFetch<Metier[]>('/api/v1/metiers')
const tenues = computed(() => (rayons.value ?? []).filter(r => r.univers === 'tenues'))
// Kits, matériel médical et articles de campagne : tout ce qui n'est ni tenue ni papeterie.
const materiel = computed(() => (rayons.value ?? []).filter(r => r.univers === 'equipement' || r.univers === 'campagnes'))
const metiersActifs = computed(() => (metiers.value ?? []).filter(m => m.nombre_produits))
// WhatsApp, premier réflexe au Mali : toujours à portée de pouce, sur chaque page (si le numéro est réglé).
const { numero: numeroWhatsapp } = await useWhatsapp()
const { livraisonOfferteDes, reseaux } = await useReglagesBoutique()
const whatsapp = computed(() => numeroWhatsapp.value
  ? `https://wa.me/${numeroWhatsapp.value}?text=${encodeURIComponent('Bonjour Bibou, j\'ai une question.')}`
  : null)

type Lien = { nom: string, lien: string, externe?: boolean }
const STRUCTURES: Lien[] = [
  { nom: 'Habiller toute l\'équipe', lien: '/commande-equipe' },
  { nom: 'Demander un devis', lien: '/services#structures' },
  { nom: 'Votre structure à vos couleurs', lien: '/a-vos-couleurs' },
  { nom: 'Entretien du linge', lien: `${config.public.sitePrestations}/entretien-du-linge`, externe: true },
]
const IDEES: Lien[] = [
  { nom: 'Nouveautés', lien: '/nouveautes' },
  { nom: 'Par couleur', lien: '/explorer' },
  { nom: 'Composer ma tenue', lien: '/composer' },
  { nom: 'Trouver une tenue en photo', lien: '/ma-photo' },
  { nom: 'Collection', lien: '/collection' },
]

// Un seul sous-menu ouvert à la fois : « tenues », « materiel », « structures » ou « espace ».
const ouvert = ref<string | null>(null)
const tiroir = ref(false)
// La souris ouvre un sous-menu en passant dessus : le clic qui suit ne doit pas le refermer.
let parSurvol = false
function survoler(nom: string | null) {
  parSurvol = nom !== null && ouvert.value !== nom
  ouvert.value = nom
}
function basculer(nom: string) {
  ouvert.value = ouvert.value === nom && !parSurvol ? null : nom
  parSurvol = false
}

watch(() => route.fullPath, () => {
  ouvert.value = null
  tiroir.value = false
})
function fermer(e: KeyboardEvent) {
  if (e.key === 'Escape') {
    ouvert.value = null
    tiroir.value = false
  }
}
onMounted(() => window.addEventListener('keydown', fermer))
onBeforeUnmount(() => window.removeEventListener('keydown', fermer))
</script>

<template>
  <div class="annonce">
    <div class="conteneur annonce-contenu">
      <div class="messages">
        <span>Brodé à votre nom à Bamako</span>
        <span class="secondaire">Orange Money, Moov Money ou espèces</span>
        <!-- Trois messages au plus : la livraison offerte, quand elle est réglée, prend la place du devis. -->
        <span v-if="livraisonOfferteDes" class="secondaire">Livraison offerte dès {{ formaterFcfa(livraisonOfferteDes) }}</span>
        <span v-else class="secondaire">Devis pour les structures de santé</span>
      </div>
      <!-- Réseaux sociaux tout en haut, à droite (sans WhatsApp : il a son bouton dans l'en-tête). -->
      <nav v-if="reseaux.length" class="reseaux-haut" aria-label="Bibou sur les réseaux sociaux"><LiensReseaux haut /></nav>
    </div>
  </div>
  <header class="entete">
    <div class="conteneur ligne-haute">
      <button type="button" class="burger" aria-label="Ouvrir le menu" :aria-expanded="tiroir" @click="tiroir = true">
        <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18M3 12h18M3 18h18" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" /></svg>
      </button>
      <NuxtLink to="/" class="lien-logo" aria-label="Bibou, accueil de la boutique">
        <img src="/marque/bibou.png" alt="Bibou" width="115" height="44" class="logo">
      </NuxtLink>
      <FormulaireRecherche class="recherche-entete" />
      <nav aria-label="Mon espace" class="mon-espace">
        <div class="espace" @mouseleave="ouvert === 'espace' && (ouvert = null)">
          <button type="button" class="bouton bouton-discret bouton-espace" :aria-expanded="ouvert === 'espace'" @click="basculer('espace')">
            Mon espace
            <ClientOnly><span v-if="favoris" class="nombre-favoris">{{ favoris }}<span class="visuellement-cache"> favoris</span></span></ClientOnly>
            <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M2 4l4 4 4-4" stroke="currentColor" stroke-width="1.8" fill="none" /></svg>
          </button>
          <div v-if="ouvert === 'espace'" class="deroulant-espace">
            <ClientOnly>
              <NuxtLink v-if="espaceEquipe" :to="espaceEquipe.lien" class="lien-equipe">{{ espaceEquipe.nom }}</NuxtLink>
            </ClientOnly>
            <NuxtLink to="/mes-commandes">Mes commandes</NuxtLink>
            <NuxtLink to="/favoris">Mes favoris</NuxtLink>
            <NuxtLink to="/mon-compte">Mon compte</NuxtLink>
            <NuxtLink to="/questions-frequentes" class="lien-aide">Questions fréquentes</NuxtLink>
            <NuxtLink to="/contact">Nous contacter</NuxtLink>
          </div>
        </div>
        <a v-if="whatsapp" :href="whatsapp" target="_blank" rel="noopener" class="bouton bouton-discret lien-whatsapp" aria-label="Nous écrire sur WhatsApp">
          <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20l1.3-4A8 8 0 1 1 8 18.7z" /></svg>
          <span class="long">WhatsApp</span>
        </a>
        <NuxtLink to="/panier" class="bouton lien-panier">
          <svg class="icone-panier" width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 8h14l-1.2 12H6.2zM9 8V6a3 3 0 0 1 6 0v2" /></svg>
          <span class="texte-panier">Panier</span>
          <span class="compteur" :class="{ vide: !nombre }">{{ nombre }}</span>
          <span class="visuellement-cache">articles</span>
        </NuxtLink>
      </nav>
    </div>

    <nav class="conteneur menu" aria-label="Rayons" @mouseleave="ouvert !== 'espace' && (ouvert = null)">
      <button type="button" class="entree" :aria-expanded="ouvert === 'tenues'" @click="basculer('tenues')" @mouseenter="survoler('tenues')">
        Tenues médicales
        <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M2 4l4 4 4-4" stroke="currentColor" stroke-width="1.8" fill="none" /></svg>
      </button>
      <div class="groupe">
        <button type="button" class="entree" :aria-expanded="ouvert === 'materiel'" @click="basculer('materiel')" @mouseenter="survoler('materiel')">
          Kits et matériel
          <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M2 4l4 4 4-4" stroke="currentColor" stroke-width="1.8" fill="none" /></svg>
        </button>
        <div v-if="ouvert === 'materiel'" class="deroulant">
          <div>
            <p class="titre-colonne">Kits et matériel</p>
            <NuxtLink v-for="r in materiel" :key="r.slug" :to="`/rayons/${r.slug}`">{{ r.nom }}</NuxtLink>
            <NuxtLink to="/univers/equipement" class="tout">Tout le matériel</NuxtLink>
          </div>
        </div>
      </div>
      <NuxtLink to="/univers/papeterie" class="entree" @mouseenter="survoler(null)">Papeterie</NuxtLink>
      <NuxtLink to="/broderie" class="entree" @mouseenter="survoler(null)">Broderie</NuxtLink>
      <div class="groupe">
        <button type="button" class="entree" :aria-expanded="ouvert === 'structures'" @click="basculer('structures')" @mouseenter="survoler('structures')">
          Structures
          <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M2 4l4 4 4-4" stroke="currentColor" stroke-width="1.8" fill="none" /></svg>
        </button>
        <div v-if="ouvert === 'structures'" class="deroulant">
          <div>
            <p class="titre-colonne">Cliniques, CSCom, pharmacies</p>
            <template v-for="l in STRUCTURES" :key="l.lien">
              <a v-if="l.externe" :href="l.lien">{{ l.nom }}</a>
              <NuxtLink v-else :to="l.lien">{{ l.nom }}</NuxtLink>
            </template>
            <NuxtLink to="/services" class="tout">Tous nos services</NuxtLink>
          </div>
        </div>
      </div>
      <NuxtLink to="/offrir" class="entree" @mouseenter="survoler(null)">Offrir</NuxtLink>
      <NuxtLink to="/promotions" class="entree" @mouseenter="survoler(null)">Promotions</NuxtLink>

      <div v-if="ouvert === 'tenues'" class="mega">
        <div>
          <p class="titre-colonne">Par type</p>
          <NuxtLink v-for="r in tenues" :key="r.slug" :to="`/rayons/${r.slug}`">{{ r.nom }}</NuxtLink>
          <NuxtLink to="/tenues-medicales" class="tout">Toutes les tenues</NuxtLink>
        </div>
        <div>
          <p class="titre-colonne">Par métier</p>
          <NuxtLink v-for="m in metiersActifs" :key="m.slug" :to="`/metiers/${m.slug}`">{{ m.nom }}</NuxtLink>
        </div>
        <div>
          <p class="titre-colonne">Trouver son style</p>
          <NuxtLink v-for="l in IDEES" :key="l.lien" :to="l.lien">{{ l.nom }}</NuxtLink>
        </div>
      </div>
    </nav>
    <div class="conteneur"><div class="fil-couture" aria-hidden="true" /></div>
  </header>

  <div v-if="tiroir" class="voile" @click="tiroir = false" />
  <aside v-if="tiroir" class="tiroir" aria-label="Menu">
    <div class="tiroir-haut">
      <img src="/marque/bibou.png" alt="Bibou" width="94" height="36">
      <button type="button" class="bouton bouton-discret" @click="tiroir = false">Fermer</button>
    </div>
    <FormulaireRecherche />
    <p class="titre-tiroir">Acheter</p>
    <details open>
      <summary>Tenues médicales</summary>
      <NuxtLink v-for="r in tenues" :key="r.slug" :to="`/rayons/${r.slug}`">{{ r.nom }}</NuxtLink>
      <p class="sous-titre-tiroir">Par métier</p>
      <NuxtLink v-for="m in metiersActifs" :key="m.slug" :to="`/metiers/${m.slug}`">{{ m.nom }}</NuxtLink>
      <NuxtLink to="/tenues-medicales" class="tout">Toutes les tenues</NuxtLink>
    </details>
    <details>
      <summary>Kits et matériel</summary>
      <NuxtLink v-for="r in materiel" :key="r.slug" :to="`/rayons/${r.slug}`">{{ r.nom }}</NuxtLink>
    </details>
    <NuxtLink to="/offrir" class="lien-tiroir">Offrir un cadeau</NuxtLink>
    <NuxtLink to="/collection" class="lien-tiroir">Collection</NuxtLink>
    <NuxtLink to="/composer" class="lien-tiroir">Composer ma tenue</NuxtLink>
    <NuxtLink to="/ma-photo" class="lien-tiroir">Trouver une tenue en photo</NuxtLink>
    <NuxtLink to="/univers/papeterie" class="lien-tiroir">Papeterie</NuxtLink>
    <NuxtLink to="/broderie" class="lien-tiroir">Broderie</NuxtLink>
    <NuxtLink to="/promotions" class="lien-tiroir">Promotions</NuxtLink>
    <p class="titre-tiroir">Pour les structures</p>
    <details>
      <summary>Structures</summary>
      <template v-for="l in STRUCTURES" :key="l.lien">
        <a v-if="l.externe" :href="l.lien">{{ l.nom }}</a>
        <NuxtLink v-else :to="l.lien">{{ l.nom }}</NuxtLink>
      </template>
      <NuxtLink to="/services" class="tout">Tous nos services</NuxtLink>
    </details>
    <p class="titre-tiroir">Aide et compte</p>
    <NuxtLink to="/questions-frequentes" class="lien-tiroir">Questions fréquentes</NuxtLink>
    <NuxtLink to="/contact" class="lien-tiroir">Nous contacter</NuxtLink>
    <NuxtLink to="/conseils" class="lien-tiroir">Conseils</NuxtLink>
    <NuxtLink to="/notre-histoire" class="lien-tiroir">Notre histoire</NuxtLink>
    <NuxtLink to="/mon-compte" class="lien-tiroir">Mon compte</NuxtLink>
    <NuxtLink v-if="espaceEquipe" :to="espaceEquipe.lien" class="lien-tiroir">Espace de l'équipe : {{ espaceEquipe.nom.toLowerCase() }}</NuxtLink>
  </aside>
</template>

<style scoped>
/* Bandeau d'annonce couleur banco, séparé par des points d'or : la signature de la maison. */
.annonce { background: var(--banco); color: var(--coton); font-size: 0.85rem; }
.annonce-contenu { display: flex; align-items: center; gap: 16px; padding-top: 7px; padding-bottom: 7px; }
.annonce .messages { flex: 1; min-width: 0; display: flex; justify-content: center; gap: 36px; }
.annonce .reseaux-haut { flex: none; color: var(--coton); }
@media (min-width: 721px) {
  .annonce .messages span + span::before { content: '·'; color: var(--or-clair); margin-right: 36px; }
}
/* Avec les réseaux à droite, deux messages tiennent sur un écran moyen. */
@media (max-width: 1240px) {
  .annonce .annonce-contenu:has(.reseaux-haut) .secondaire + .secondaire { display: none; }
}
@media (max-width: 720px) {
  .annonce .messages { gap: 0; justify-content: flex-start; }
  .annonce .secondaire { display: none; }
  .annonce .secondaire:first-of-type { display: inline; }
  .annonce .secondaire:first-of-type::before { content: '\00a0·\00a0'; }
  /* Téléphone : un seul message, les icônes des réseaux à droite. */
  .annonce .annonce-contenu:has(.reseaux-haut) .secondaire { display: none; }
  .annonce .annonce-contenu:not(:has(.reseaux-haut)) .messages { justify-content: center; }
}
.entete { background: var(--coton); position: sticky; top: 0; z-index: 20; }
.entete .fil-couture { opacity: 0.75; }
.ligne-haute { display: flex; align-items: center; gap: 12px; min-height: 66px; }
.burger { display: none; flex-shrink: 0; padding: 8px; border: 0; background: transparent; color: var(--texte); cursor: pointer; }
.burger svg { width: 24px; max-width: none; }
.lien-logo { display: flex; align-items: flex-end; gap: 10px; text-decoration: none; flex-shrink: 0; }
.logo { height: 40px; width: auto; }
/* Plus précis que la règle propre au composant enfant : ne dépend pas de l'ordre des styles. */
.ligne-haute .recherche-entete { flex: 1; max-width: 460px; margin: 0 auto; }
.mon-espace { display: flex; align-items: center; gap: 4px; margin-left: auto; }
.espace { position: relative; }
.bouton-espace { gap: 6px; white-space: nowrap; }
.deroulant-espace {
  position: absolute; top: 100%; right: 0; z-index: 30; min-width: 210px; display: grid; padding: 8px;
  background: var(--surface); border: 1px solid var(--bordure); border-radius: var(--rayon); box-shadow: var(--ombre);
}
.deroulant-espace a { padding: 9px 12px; border-radius: 10px; color: var(--texte); text-decoration: none; font-weight: 600; }
.deroulant-espace a:hover { background: var(--primaire-clair); color: var(--primaire-fonce); }
.deroulant-espace .lien-equipe { color: var(--primaire); border-bottom: 1px solid var(--bordure); border-radius: 10px 10px 0 0; }
.nombre-favoris {
  min-width: 18px; height: 18px; border-radius: 999px; padding: 0 4px;
  background: var(--accent); color: var(--texte); font-size: 0.72rem; font-weight: 800; display: grid; place-items: center;
}
.lien-whatsapp { gap: 6px; padding: 0 0.7em; color: #0b7a3e; white-space: nowrap; }
.lien-whatsapp svg { fill: none; stroke: currentColor; stroke-width: 2; stroke-linejoin: round; max-width: none; }
.lien-panier { padding: 0 0.9em 0 1.1em; }
.compteur {
  min-width: 24px; height: 24px; padding: 0 6px; border-radius: 999px; display: inline-grid; place-items: center;
  background: var(--accent); color: var(--texte); font-size: 0.82rem; font-weight: 800;
}
.compteur.vide { background: rgba(255, 255, 255, 0.25); color: #fff; }
.menu { display: flex; flex-wrap: wrap; gap: 2px; position: relative; padding-bottom: 6px; }
.entree {
  display: inline-flex; align-items: center; gap: 6px; padding: 8px 12px; border: 0; border-radius: 8px;
  background: transparent; font: inherit; font-weight: 650; color: var(--texte); text-decoration: none; white-space: nowrap; cursor: pointer;
}
.entree:hover, .entree[aria-expanded='true'] { background: var(--primaire-clair); color: var(--primaire-fonce); }
/* Rubrique ouverte : soulignée d'un point de couture orange, comme une broderie. */
.entree.router-link-active { color: var(--primaire); text-decoration: underline dashed var(--accent) 2px; text-underline-offset: 8px; }
.mega {
  position: absolute; top: 100%; left: 16px; right: 16px; z-index: 30; display: grid; gap: 24px;
  grid-template-columns: repeat(3, minmax(0, 1fr)); padding: 22px 26px; background: var(--surface);
  border: 1px solid var(--bordure); border-radius: 0 0 var(--rayon) var(--rayon); box-shadow: var(--ombre);
}
.mega div { display: grid; gap: 4px; align-content: start; }
.mega a { color: var(--texte); text-decoration: none; padding: 4px 0; }
.mega a:hover { color: var(--primaire); }
.titre-colonne { margin: 0 0 6px; font-weight: 800; color: var(--primaire-fonce); }
.mega .tout { font-weight: 700; color: var(--primaire); }
/* Sous-menu d'une seule colonne, posé sous son entrée. */
.groupe { position: relative; }
.deroulant {
  position: absolute; top: 100%; left: 0; z-index: 30; min-width: 270px; display: grid; gap: 4px; padding: 18px 22px;
  background: var(--surface); border: 1px solid var(--bordure); border-radius: 0 0 var(--rayon) var(--rayon); box-shadow: var(--ombre);
}
.deroulant div { display: grid; gap: 4px; }
.deroulant a { color: var(--texte); text-decoration: none; padding: 4px 0; white-space: nowrap; }
.deroulant a:hover { color: var(--primaire); }
.deroulant .tout { font-weight: 700; color: var(--primaire); }
.deroulant .titre-colonne { white-space: nowrap; }
.icone-panier { display: none; fill: none; stroke: currentColor; stroke-width: 2; stroke-linejoin: round; }
/* Téléphone : favoris et commandes passent dans la barre d'onglets du bas ; la recherche prend
   toute la largeur sous le logo, toujours visible. */
@media (max-width: 900px) {
  .burger { display: block; }
  .menu { display: none; }
  .ligne-haute { gap: 6px; flex-wrap: wrap; min-height: 0; padding-top: 8px; padding-bottom: 10px; }
  .ligne-haute .recherche-entete { order: 10; flex: 1 0 100%; min-width: 0; max-width: none; margin: 2px 0 0; }
  .espace { display: none; }
  .lien-whatsapp { min-width: 46px; padding: 0; justify-content: center; }
  .lien-whatsapp .long { display: none; }
  .lien-panier { position: relative; min-width: 46px; padding: 0; background: transparent; color: var(--texte); }
  .lien-panier:hover { background: var(--primaire-clair); }
  .icone-panier { display: block; }
  .texte-panier { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
  .lien-panier .compteur { position: absolute; top: 2px; right: -2px; min-width: 18px; height: 18px; padding: 0 4px; font-size: 0.7rem; }
  .lien-panier .compteur.vide { display: none; }
}
@media (max-width: 440px) {
  .logo { height: 34px; }
  .burger { padding: 6px 4px; }
}
.voile { position: fixed; inset: 0; background: rgba(23, 21, 58, 0.45); z-index: 40; }
.tiroir {
  position: fixed; inset: 0 auto 0 0; width: min(86vw, 360px); z-index: 50; background: var(--surface);
  padding: 16px; display: grid; gap: 10px; align-content: start; overflow-y: auto;
}
.tiroir-haut { display: flex; justify-content: space-between; align-items: center; }
.tiroir details { border-bottom: 1px solid var(--bordure); padding: 6px 0; }
.tiroir summary { font-weight: 750; padding: 8px 0; cursor: pointer; }
.tiroir details a { display: block; padding: 8px 12px; color: var(--texte); text-decoration: none; }
.tiroir details .tout { font-weight: 700; color: var(--primaire); }
.titre-tiroir { margin: 10px 0 0; font-size: 0.8rem; font-weight: 800; color: var(--texte-doux); text-transform: none; }
.sous-titre-tiroir { margin: 8px 12px 0; font-weight: 750; color: var(--texte-doux); }
.lien-tiroir { padding: 10px 0; font-weight: 650; color: var(--texte); text-decoration: none; border-bottom: 1px solid var(--bordure); }
</style>
